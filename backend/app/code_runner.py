import os
import shutil
import tempfile
from typing import Any, Dict, Optional
from .config import PYTHON_BIN
from .sandbox import SandboxRunner, RunResult


class PythonCodeRunner:
    """
    Executes Python 3 code in an isolated sandbox with resource controls,
    process-group supervision, and output bounding.
    """

    def __init__(
        self,
        python_path: str = PYTHON_BIN,
        timeout_seconds: float = 10.0,
        memory_limit_mb: int = 256
    ):
        self.python_path = python_path
        self.timeout_seconds = timeout_seconds
        self.sandbox = SandboxRunner(
            python_bin=python_path,
            timeout_seconds=timeout_seconds,
            memory_limit_mb=memory_limit_mb
        )

    async def run_code(
        self,
        files: Dict[str, str],
        entry_file: str = "solution.py",
        extra_args: Optional[list] = None
    ) -> Dict[str, Any]:
        """
        Writes files to a temp directory, executes entry_file within the sandbox, and captures output.
        """
        temp_dir = tempfile.mkdtemp(prefix="sd_interview_py_")
        try:
            for filename, content in files.items():
                file_path = os.path.join(temp_dir, filename)
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)

            entry_path = os.path.join(temp_dir, entry_file)
            if not os.path.exists(entry_path):
                return {
                    "success": False,
                    "stdout": "",
                    "stderr": f"Entry file '{entry_file}' not found.",
                    "exit_code": -1,
                    "duration_ms": 0.0
                }

            cmd = [self.python_path, "-u", entry_file]
            if extra_args:
                cmd.extend(extra_args)

            result: RunResult = await self.sandbox.execute(
                cmd=cmd,
                cwd=temp_dir,
                timeout=self.timeout_seconds
            )
            return result.to_dict()

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    async def run_tests(
        self,
        files: Dict[str, str],
        test_file: str = "test_solution.py"
    ) -> Dict[str, Any]:
        """
        Executes unittest on the specified test file within the sandbox.
        """
        temp_dir = tempfile.mkdtemp(prefix="sd_interview_test_")
        try:
            for filename, content in files.items():
                file_path = os.path.join(temp_dir, filename)
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)

            cmd = [self.python_path, "-m", "unittest", test_file]
            result: RunResult = await self.sandbox.execute(
                cmd=cmd,
                cwd=temp_dir,
                timeout=self.timeout_seconds
            )
            return result.to_dict()

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
