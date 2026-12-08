import unittest
import asyncio
from app.code_runner import PythonCodeRunner

class TestPythonCodeRunner(unittest.TestCase):
    def setUp(self):
        self.runner = PythonCodeRunner(timeout_seconds=5.0)

    def test_run_successful_code(self):
        files = {
            "solution.py": "print('HELLO FROM PYTHON 3.12')\nprint(2 + 2)"
        }
        res = asyncio.run(self.runner.run_code(files))
        self.assertTrue(res["success"])
        self.assertIn("HELLO FROM PYTHON 3.12", res["stdout"])
        self.assertIn("4", res["stdout"])
        self.assertEqual(res["exit_code"], 0)

    def test_run_code_with_error(self):
        files = {
            "solution.py": "raise ValueError('Intentional Error')"
        }
        res = asyncio.run(self.runner.run_code(files))
        self.assertFalse(res["success"])
        self.assertIn("ValueError: Intentional Error", res["stderr"])
        self.assertNotEqual(res["exit_code"], 0)

    def test_run_unit_tests(self):
        files = {
            "solution.py": "def add(a, b): return a + b",
            "test_solution.py": """import unittest
from solution import add

class TestAdd(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(10, 20), 30)

if __name__ == '__main__':
    unittest.main()
"""
        }
        res = asyncio.run(self.runner.run_tests(files, "test_solution.py"))
        self.assertTrue(res["success"])
        self.assertEqual(res["exit_code"], 0)

    def test_timeout_protection(self):
        runner_short = PythonCodeRunner(timeout_seconds=1.0)
        files = {
            "solution.py": "import time\nwhile True: time.sleep(0.1)"
        }
        res = asyncio.run(runner_short.run_code(files))
        self.assertFalse(res["success"])
        self.assertIn("timed out", res["stderr"])

if __name__ == "__main__":
    unittest.main()
