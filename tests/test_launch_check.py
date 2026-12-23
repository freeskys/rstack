"""`catalog.py --check` turns the Orca launch check into one short verdict per role."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "skills/rstack-changes-model/scripts/catalog.py"

FAKE_ORCA = '''#!{python}
import json, os, sys
args = sys.argv[1:]
world = json.loads(os.environ["FAKE_WORLD"])
with open(os.environ["QUERY_LOG"], "a") as log:
    log.write(" ".join(args) + "\\n")
def reply(result):
    print(json.dumps({{"ok": True, "result": result}}))
if "--help" in args:
    print("Options:\\n  " + world["help"])
    sys.exit(0)
env = args[args.index("--environment") + 1]
if args[0:2] == ["agent", world.get("broken")]:
    print(json.dumps({{"ok": False, "error": {{"message": "catalog broke"}}}}))
    sys.exit(1)
if env == "nope":
    print(json.dumps({{"ok": False, "error": {{"message": "Unknown Orca server"}}}}, indent=2))
    sys.exit(1)
if args[0] == "status":
    caps = [] if env in world["no_capability"] else ["orchestration.worker-launch-preferences.v1"]
    state = world.get("states", {{}}).get(env, world["state"])
    reply({{"runtime": {{"reachable": True, "state": state, "capabilities": caps}}}})
elif args[1] == "installed":
    reply({{"agents": [{{"id": i, "name": n}} for i, n in
          (("claude", "Claude"), ("dsh", "DeepSeek Harness"), ("codex", "Codex"), ("opencode", "OpenCode"), ("kilo", "Kilo"))]}})
else:
    reply({{"models": [{{"id": "m1", "efforts": [{{"value": "medium"}}]}}, {{"id": "bare"}}]}})
'''

HELP = ("--model supports Claude, Codex and Grok opaque provider model ids; --effort requires --model. "
        "DeepSeek Harness (dsh) takes a model and optional --effort in Chat mode. "
        "OpenCode model selection requires an existing worktree. Other agents, including kilo, use their config.")


class LaunchCheckTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.orca = self.root / "orca"
        self.orca.write_text(FAKE_ORCA.format(python=sys.executable))
        self.orca.chmod(0o755)
        self.log = self.root / "queries.log"
        self.log.write_text("")
        self.world = {"help": HELP, "state": "ready", "no_capability": []}

    def check(self, *args, orca=True, env=None):
        command = [sys.executable, str(SCRIPT), "--check", *args]
        if orca:
            command += ["--orca", str(self.orca)]
        environment = {k: v for k, v in os.environ.items() if not k.startswith("ORCA_")}
        environment.update({"FAKE_WORLD": json.dumps(self.world), "QUERY_LOG": str(self.log), **(env or {})})
        done = subprocess.run(command, capture_output=True, text=True, env=environment)
        self.assertEqual(done.stderr, "")
        return done.returncode, json.loads(done.stdout)

    def queries(self):
        return self.log.read_text().splitlines()

    def test_launchable_roles_are_ok_and_each_command_runs_once(self):
        code, out = self.check("execution=claude:m1:medium", "review=claude:bare:default")
        self.assertEqual(code, 0)
        self.assertEqual([r["verdict"] for r in out["roles"]], ["ok", "ok"])
        self.assertEqual((out["runtime"], out["launch_preferences"]), ("ready", "ok"))
        self.assertEqual(len(self.queries()), len(set(self.queries())))
        self.assertEqual(len(self.queries()), 4)

    def test_no_roles_reports_the_runtime_only(self):
        code, out = self.check()
        self.assertEqual((code, out["runtime"], out["roles"]), (0, "ready", []))
        self.assertEqual(self.queries(), ["status --environment local --json"])

    def test_each_bad_input_is_named(self):
        cases = {
            "execution=grok:m1:medium": "not installed",
            "execution=claude:absent:medium": "model is not listed",
            "execution=claude:m1:max": "does not support effort max",
            "execution=kilo:m1:medium": "does not accept --model",
            "execution=opencode:absent:default": "model is not listed",
            "execution=opencode:m1:medium": "save default",
        }
        for role, reason in cases.items():
            with self.subTest(role=role):
                code, out = self.check(role)
                self.assertEqual((code, out["roles"][0]["verdict"]), (1, "fail"))
                self.assertIn(reason, " ".join(out["roles"][0]["problems"]))

    def test_what_cannot_be_confirmed_is_unverified(self):
        code, out = self.check("execution=claude:bare:medium")
        self.assertEqual((code, out["roles"][0]["verdict"]), (1, "unverified"))
        self.world["help"] = "nothing useful"
        self.assertEqual(self.check("execution=claude:m1:medium")[1]["roles"][0]["verdict"], "unverified")

    def test_a_session_harness_does_not_need_worker_start_to_take_the_model(self):
        self.world.update(help="nothing useful", no_capability=["local"])
        code, out = self.check("execution=opencode:m1:default")
        self.assertEqual((code, out["roles"][0]["verdict"], out["roles"][0]["start"]), (0, "ok", "session"))
        self.assertEqual(self.check("review=claude:m1:medium")[1]["roles"][0]["start"], "worker-start")

    def test_a_role_without_an_override_only_needs_the_harness(self):
        self.world["no_capability"] = ["local"]
        code, out = self.check("execution=claude")
        self.assertEqual((code, out["roles"][0]["verdict"]), (0, "ok"))

    def test_override_needs_the_capability_on_run_home_and_paired_server(self):
        for missing in ("local", "box"):
            with self.subTest(missing=missing):
                self.world["no_capability"] = [missing]
                code, out = self.check("execution=claude:m1:medium", "--environment", "box")
                self.assertEqual((code, out["launch_preferences"]), (1, f"missing on {missing}"))
                self.assertEqual(out["roles"][0]["verdict"], "fail")

    def test_unready_or_unknown_runtime_fails(self):
        self.world["state"] = "starting"
        self.assertEqual(self.check()[0], 1)
        code, out = self.check("execution=claude:m1:medium", "--environment", "nope")
        self.assertEqual(code, 1)
        self.assertIn("Unknown Orca server", out["runtime"])

    def test_worktree_selector_reaches_both_catalog_commands(self):
        self.check("execution=claude:m1:medium", "--worktree", "id:7")
        self.assertEqual(sum("--worktree id:7" in q for q in self.queries()), 2)

    def test_executable_follows_the_documented_order(self):
        code, out = self.check(orca=False, env={"ORCA_CLI_COMMAND": str(self.orca), "PATH": ""})
        self.assertEqual(out["orca"], str(self.orca))
        missing = str(self.root / "gone")
        code, out = self.check(orca=False, env={"ORCA_CLI_COMMAND": missing})
        self.assertEqual((code, out["orca"]), (1, missing))
        self.assertNotEqual(out["runtime"], "ready")

    def test_effort_needs_the_help_to_confirm_it(self):
        for agent, text in (("dsh", HELP), ("claude", "--model supports Claude ids.")):
            with self.subTest(agent=agent):
                self.world["help"] = text
                code, out = self.check(f"execution={agent}:m1:medium")
                self.assertEqual((code, out["roles"][0]["verdict"]), (1, "unverified"))
                self.assertIn("--effort", " ".join(out["roles"][0]["problems"]))

    def test_failed_catalog_commands_are_unverified(self):
        for broken in ("installed", "models"):
            with self.subTest(broken=broken):
                self.world["broken"] = broken
                code, out = self.check("execution=claude:m1:medium")
                self.assertEqual((code, out["roles"][0]["verdict"]), (1, "unverified"))
                self.assertIn("catalog broke", " ".join(out["roles"][0]["problems"]))

    def test_run_home_that_is_not_ready_is_unverified(self):
        self.world["states"] = {"local": "starting"}
        code, out = self.check("execution=claude:m1:medium", "--environment", "box")
        self.assertEqual((code, out["launch_preferences"]), (1, "unconfirmed on local"))
        self.assertEqual(out["roles"][0]["verdict"], "unverified")

    def test_fallback_executable_names(self):
        spec = importlib.util.spec_from_file_location("catalog_under_test", SCRIPT)
        catalog = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {spec.name: catalog}):
            spec.loader.exec_module(catalog)
        for env, platform, expected in (
            ({"ORCA_DEV_REPO_ROOT": "/r"}, "linux", "orca-dev"),
            ({}, "linux", "orca-ide"),
            ({"ORCA_TERMINAL_HANDLE": "t"}, "linux", "orca"),
            ({}, "darwin", "orca"),
        ):
            with self.subTest(expected=expected, platform=platform), \
                    mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "platform", platform):
                self.assertEqual(catalog.resolve_orca_cli(), expected)


if __name__ == "__main__":
    unittest.main()
