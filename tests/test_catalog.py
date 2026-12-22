"""The model selector loads every harness catalog once and reuses the cache."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/rstack-changes-model/scripts/catalog.py"


def ids(models):
    return [model if isinstance(model, str) else model["id"] for model in models]


def write_executable(path: Path, body: str) -> None:
    path.write_text(textwrap.dedent(body).lstrip("\n"))
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class CatalogScriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.bin = root / "bin"
        self.bin.mkdir()
        self.home = root / "home"
        self.log = root / "queries.log"
        self.cache = root / "harness-catalog.json"
        self.log.write_text("")
        self._install_fakes()
        catalog = self.home / ".claude/cache/model-catalog"
        catalog.mkdir(parents=True)
        (catalog / "catalog.json").write_text(json.dumps({
            "catalog": {
                "config": {
                    "models": [{
                        "id": "claude-sonnet-5-5",
                        "thinking": {"effort_options": [{"id": "medium"}, {"id": "high"}]},
                    }]
                }
            }
        }))
        self.env = {
            **os.environ,
            "PATH": str(self.bin),
            "HOME": str(self.home),
            "QUERY_LOG": str(self.log),
        }

    def _install_fakes(self):
        write_executable(self.bin / "claude", """\
            #!/bin/sh
            printf 'claude\\n' >> "$QUERY_LOG"
            exit 1
            """)
        write_executable(self.bin / "grok", """\
            #!/bin/sh
            printf 'grok\\n' >> "$QUERY_LOG"
            printf 'Available models:\\n  * grok-4.7 (default)\\n  - grok-4.6\\n'
            """)
        write_executable(self.bin / "codex", """\
            #!/bin/sh
            printf 'codex\\n' >> "$QUERY_LOG"
            printf '%s\\n' '{"models":[{"slug":"gpt-6.2-sol","default_reasoning_level":"high","supported_reasoning_levels":[{"effort":"medium"},{"effort":"high"}]}]}'
            """)
        write_executable(self.bin / "opencode", """\
            #!/bin/sh
            printf 'opencode\\n' >> "$QUERY_LOG"
            printf 'provider/model-a\\nprovider/model-b\\n'
            """)
        write_executable(self.bin / "orca", """\
            #!/bin/sh
            printf 'orca %s\\n' "$*" >> "$QUERY_LOG"
            if [ "$2" = "installed" ]; then
              printf '%s\\n' '{"result":{"agents":[{"id":"grok"}]}}'
            else
              printf '%s\\n' '{"result":{"models":[{"id":"grok-4.7","defaultEffort":"high","efforts":[{"value":"high"},{"value":"low"}]}]}}'
            fi
            """)

    def run_catalog(self, *args):
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--cache", str(self.cache), *args],
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.stdout = completed.stdout
        return json.loads(completed.stdout)

    def queries(self):
        return [line for line in self.log.read_text().splitlines() if line]

    def test_first_run_lists_every_installed_catalog(self):
        snapshot = self.run_catalog()
        by_id = {item["id"]: item for item in snapshot["harnesses"]}
        self.assertEqual(by_id["grok"]["models"], [{"id": "grok-4.7", "default": True}, "grok-4.6"])
        # A model that supports medium, the effort every role uses, is listed by ID alone.
        self.assertEqual(by_id["codex"]["models"], ["gpt-6.2-sol"])
        self.assertEqual(by_id["opencode"]["models"], ["provider/model-a", "provider/model-b"])
        self.assertEqual(by_id["claude"]["models"], ["claude-sonnet-5-5"])
        self.assertNotIn("\n ", self.stdout.strip())
        self.assertFalse(by_id["pi"]["installed"])
        self.assertFalse(by_id["kilo"]["installed"])
        self.assertFalse(by_id["antigravity"]["installed"])
        # Without medium, the efforts the model does list are kept so the picker can choose the first.
        self.assertEqual(snapshot["orca"]["agents"][0]["models"], [{"id": "grok-4.7", "efforts": ["high", "low"]}])
        self.assertIn("grok", self.queries())
        self.assertIn("codex", self.queries())
        self.assertIn("opencode", self.queries())
        self.assertNotIn("claude", self.queries())
        self.assertTrue(any(line.startswith("orca ") for line in self.queries()))

    def test_orca_agent_matching_its_harness_is_not_repeated(self):
        write_executable(self.bin / "orca", """\
            #!/bin/sh
            if [ "$2" = "installed" ]; then
              printf '%s\\n' '{"result":{"agents":[{"id":"codex"}]}}'
            else
              printf '%s\\n' '{"result":{"models":[{"id":"gpt-6.2-sol","efforts":[{"value":"medium"}]}]}}'
            fi
            """)
        snapshot = self.run_catalog()
        self.assertEqual(snapshot["orca"]["agents"][0]["models"], "same as harness")

    def test_defaults_come_from_the_skill_without_querying(self):
        defaults = self.run_catalog("--defaults")
        self.assertEqual(self.queries(), [])
        self.assertEqual(set(defaults), {"defaults"})
        roles = {row["Role"]: row for row in defaults["defaults"]["roles"]}
        self.assertEqual(roles["Execution"]["Model"], "`claude-sonnet-5-6`")
        self.assertNotIn("Review", roles)
        tiers = {row["Harness"]: row for row in defaults["defaults"]["tiers"]}
        self.assertEqual(tiers["Grok Build"]["Plan tier"], "`grok-4.7`")
        self.assertTrue(defaults["defaults"]["review"].startswith("Review follows Execution"))
        snapshot = self.run_catalog()
        self.assertEqual(snapshot["defaults"], defaults["defaults"])

    def test_second_run_reuses_the_cache(self):
        self.run_catalog()
        after_first = self.queries()
        snapshot = self.run_catalog()
        self.assertEqual(self.queries(), after_first)
        grok = next(item for item in snapshot["harnesses"] if item["id"] == "grok")
        self.assertTrue(grok["cached"])
        self.assertTrue(snapshot["orca"]["cached"])

    def test_refresh_queries_again(self):
        self.run_catalog()
        after_first = len(self.queries())
        self.run_catalog("--refresh")
        self.assertGreater(len(self.queries()), after_first)

    def test_changed_executable_refreshes_only_that_harness(self):
        self.run_catalog()
        after_first = self.queries()
        grok = self.bin / "grok"
        os.utime(grok, (grok.stat().st_atime, grok.stat().st_mtime + 5))
        snapshot = self.run_catalog()
        new_queries = self.queries()[len(after_first):]
        self.assertEqual(new_queries, ["grok"])
        grok_row = next(item for item in snapshot["harnesses"] if item["id"] == "grok")
        self.assertFalse(grok_row["cached"])

    def test_unsupported_orca_model_override_is_cached(self):
        write_executable(self.bin / "orca", """\
            #!/bin/sh
            printf 'orca %s\\n' "$*" >> "$QUERY_LOG"
            if [ "$2" = "installed" ]; then
              printf '%s\\n' '{"result":{"agents":[{"id":"grok"},{"id":"hermes"}]}}'
            elif [ "$4" = "hermes" ]; then
              printf '%s\\n' '{"ok":false,"error":{"code":"capability_unsupported","message":"no model override"}}'
              exit 1
            else
              printf '%s\\n' '{"result":{"models":[{"id":"grok-4.7","efforts":[{"value":"high"}]}]}}'
            fi
            """)
        self.run_catalog()
        after_first = self.queries()
        snapshot = self.run_catalog()
        self.assertEqual(self.queries(), after_first)
        hermes = next(agent for agent in snapshot["orca"]["agents"] if agent["id"] == "hermes")
        self.assertEqual(hermes["models"], [])
        self.assertIsNone(hermes["error"])
        self.assertIn("no model override", hermes["note"])
        self.assertTrue(snapshot["orca"]["cached"])

    def test_expired_cache_queries_again(self):
        self.run_catalog()
        saved = json.loads(self.cache.read_text())
        saved["entries"]["codex"]["fetched_at"] = 0
        self.cache.write_text(json.dumps(saved))
        after_first = self.queries()
        self.run_catalog()
        new_queries = self.queries()[len(after_first):]
        self.assertEqual(new_queries, ["codex"])


if __name__ == "__main__":
    unittest.main()
