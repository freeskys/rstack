from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / 'skills/rstack-sandbox'
SKILL = (DIR / 'SKILL.md').read_text()
DETECT = DIR / 'tools/detect-sbx.sh'


class SandboxSkillTest(unittest.TestCase):
    def test_skill_covers_setup_guard_git_handoff_and_cleanup(self):
        for term in ('distinct harness', 'sbx create --clone', 'sbx secret ls', 'sbx skills ls',
                     'rtk --version', 'sbx policy allow network', 'is off only for', 'stays on',
                     'does not push', 'SSH agent', '.git/hooks', 'git fetch sandbox-', 'cat-file',
                     'sbx rm', 'receipt', 'agentForwardingEnabled', '--cpus', 'host.docker.internal', 'sbx run --detach --name', '## Without Orca', 'sbx exec'):
            self.assertIn(term, SKILL)

    def test_detect_sbx_reports_absent_unusable_and_ready(self):
        def run(version, ls_ok, version_exit=0):
            with tempfile.TemporaryDirectory() as d:
                if version:
                    fake = Path(d) / 'sbx'
                    fake.write_text(
                        '#!/bin/sh\n'
                        'if [ "$1" = --version ]; then echo "sbx version %s"; exit %d; fi\n'
                        'if [ "$*" = "--no-input ls --quiet" ]; then\n'
                        '  if [ %d -ne 0 ]; then echo "login service cooling down" >&2; exit 1; fi\n'
                        '  exit 0\n'
                        'fi\nexit 1\n' % (version, version_exit, 0 if ls_ok else 1)
                    )
                    fake.chmod(0o755)
                env = dict(os.environ, PATH=d + ':/usr/bin:/bin')
                r = subprocess.run(['/bin/sh', str(DETECT)], env=env, capture_output=True, text=True)
                return r.returncode, r.stdout.strip()

        self.assertEqual(run(None, False), (1, 'sbx=absent'))
        self.assertEqual(run('v0.36.9', True)[1].split(' ')[0], 'sbx=unusable')
        self.assertEqual(run('v0.56.0', False), (1, 'sbx=unusable login service cooling down'))
        self.assertEqual(run('v0.56.0', True, version_exit=1), (1, 'sbx=unusable cannot read version'))
        self.assertEqual(run('v0.56.0', True), (0, 'sbx=ready'))


if __name__ == '__main__':
    unittest.main()
