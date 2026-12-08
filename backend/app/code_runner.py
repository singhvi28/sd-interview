import asyncio
import os
import shutil
import tempfile
import time
from typing import Dict, Any, Optional
from .config import PYTHON_BIN

class PythonCodeRunner:
    """
    Executes Python 3 code in an isolated subprocess using the system's global Python 3.12.3 binary.
    """
    def __init__(self, python_path: str = PYTHON_BIN, timeout_seconds: float = 10.0):
        self.python_path = python_path
        self.timeout_seconds = timeout_seconds

    async def run_code(
        self,
        files: Dict[str, str],
        entry_file: str = "solution.py",
        extra_args: Optional[list] = None
    ) -> Dict[str, Any]:
        """
        Writes files to a temp directory, executes entry_file with Python 3, and captures output.
        """
        temp_dir = tempfile.mkdtemp(prefix="sd_interview_py_")
        try:
            # Write all provided files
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

            cmd = [self.python_path, "-u", entry_path]
            if extra_args:
                cmd.extend(extra_args)

            start_t = time.perf_counter()
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=temp_dir
            )

            try:
                stdout_data, stderr_data = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout_seconds
                )
                duration_ms = (time.perf_counter() - start_t) * 1000.0
                stdout = stdout_data.decode("utf-8", errors="replace")
                stderr = stderr_data.decode("utf-8", errors="replace")
                exit_code = process.returncode or 0

                return {
                    "success": exit_code == 0,
                    "stdout": stdout,
                    "stderr": stderr,
                    "exit_code": exit_code,
                    "duration_ms": round(duration_ms, 2)
                }

            except asyncio.TimeoutError:
                try:
                    process.kill()
                    await process.wait()
                except Exception:
                    pass
                duration_ms = (time.perf_counter() - start_t) * 1000.0
                return {
                    "success": False,
                    "stdout": "",
                    "stderr": f"Execution timed out after {self.timeout_seconds} seconds (possible infinite loop).",
                    "exit_code": -9,
                    "duration_ms": round(duration_ms, 2)
                }

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    async def run_tests(
        self,
        files: Dict[str, str],
        test_file: str = "test_solution.py"
    ) -> Dict[str, Any]:
        """
        Executes unittest on the specified test file.
        """
        temp_dir = tempfile.mkdtemp(prefix="sd_interview_test_")
        try:
            for filename, content in files.items():
                file_path = os.path.join(temp_dir, filename)
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)

            cmd = [self.python_path, "-m", "unittest", test_file]
            start_t = time.perf_counter()
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=temp_dir
            )

            try:
                stdout_data, stderr_data = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout_seconds
                )
                duration_ms = (time.perf_counter() - start_t) * 1000.0
                stdout = stdout_data.decode("utf-8", errors="replace")
                stderr = stderr_data.decode("utf-8", errors="replace")
                exit_code = process.returncode or 0

                return {
                    "success": exit_code == 0,
                    "stdout": stdout,
                    "stderr": stderr,
                    "exit_code": exit_code,
                    "duration_ms": round(duration_ms, 2)
                }
            except asyncio.TimeoutError:
                try:
                    process.kill()
                    await process.wait()
                except Exception:
                    pass
                return {
                    "success": False,
                    "stdout": "",
                    "stderr": f"Unit tests timed out after {self.timeout_seconds} seconds.",
                    "exit_code": -9,
                    "duration_ms": round(self.timeout_seconds * 1000, 2)
                }
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
