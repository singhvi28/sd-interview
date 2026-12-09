import asyncio
import os
import unittest
from app.code_runner import PythonCodeRunner
from app.sandbox import SandboxRunner


class TestSandboxRunner(unittest.TestCase):
    def setUp(self):
        self.runner = PythonCodeRunner(timeout_seconds=3.0)

    def test_network_denial(self):
        files = {
            "solution.py": """
import urllib.request
try:
    urllib.request.urlopen('http://example.com', timeout=1)
    print('NETWORK_SUCCESS')
except Exception as e:
    print(f'NETWORK_BLOCKED: {type(e).__name__}')
"""
        }
        res = asyncio.run(self.runner.run_code(files))
        self.assertTrue(res["success"])
        self.assertIn("NETWORK_BLOCKED", res["stdout"])
        self.assertNotIn("NETWORK_SUCCESS", res["stdout"])

    def test_sensitive_filesystem_protection(self):
        files = {
            "solution.py": """
import os
try:
    with open('/etc/shadow', 'r') as f:
        print('SHADOW_LEAKED')
except Exception as e:
    print(f'SHADOW_BLOCKED: {type(e).__name__}')

try:
    ssh_path = os.path.expanduser('~/.ssh/id_rsa')
    with open(ssh_path, 'r') as f:
        print('SSH_LEAKED')
except Exception as e:
    print(f'SSH_BLOCKED: {type(e).__name__}')
"""
        }
        res = asyncio.run(self.runner.run_code(files))
        self.assertTrue(res["success"])
        self.assertIn("SHADOW_BLOCKED", res["stdout"])
        self.assertIn("SSH_BLOCKED", res["stdout"])
        self.assertNotIn("SHADOW_LEAKED", res["stdout"])
        self.assertNotIn("SSH_LEAKED", res["stdout"])

    def test_fork_bomb_and_timeout_termination(self):
        # Even with recursive forks, supervisor must terminate process group within timeout
        files = {
            "solution.py": """
import os, time
try:
    while True:
        os.fork()
except Exception:
    time.sleep(10)
"""
        }
        runner = PythonCodeRunner(timeout_seconds=1.5)
        res = asyncio.run(runner.run_code(files))
        self.assertFalse(res["success"])
        self.assertIn("timed out", res["stderr"])

    def test_output_capping(self):
        files = {
            "solution.py": "print('A' * 200000)"
        }
        res = asyncio.run(self.runner.run_code(files))
        self.assertTrue(res["success"])
        self.assertIn("[Output truncated: exceeded 100KB limit]", res["stdout"])
        self.assertLessEqual(len(res["stdout"]), 110000)


if __name__ == "__main__":
    unittest.main()
