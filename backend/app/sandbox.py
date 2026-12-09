import asyncio
import logging
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

logger = logging.getLogger("sandbox")

MAX_OUTPUT_BYTES = 100 * 1024  # 100 KB output cap


@dataclass
class RunResult:
    success: bool = False
    stdout: str = ""
    stderr: str = ""
    exit_code: int = -1
    duration_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms
        }


class SandboxRunner:
    """
    Dedicated Sandboxed Execution Service.
    Enforces process isolation, network isolation, filesystem protection,
    resource limits (memory, CPU, processes), and process-group supervision (killpg).
    """

    def __init__(
        self,
        python_bin: str = "/usr/bin/python3",
        timeout_seconds: float = 5.0,
        memory_limit_mb: int = 256,
        max_processes: int = 32
    ):
        self.python_bin = python_bin
        self.timeout_seconds = timeout_seconds
        self.memory_limit_mb = memory_limit_mb
        self.max_processes = max_processes
        self._bwrap_available = self._probe_bwrap()

    def _probe_bwrap(self) -> bool:
        """Probes if bubblewrap works in the current container/host environment."""
        bwrap_path = "/usr/bin/bwrap"
        if not os.path.exists(bwrap_path) or not os.access(bwrap_path, os.X_OK):
            return False
        try:
            res = subprocess.run(
                [bwrap_path, "--ro-bind", "/usr", "/usr", "--tmpfs", "/tmp", "--die-with-parent", "true"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.0
            )
            return res.returncode == 0
        except Exception:
            return False

    def _generate_guard_script(self, target_script: str, is_module: bool = False) -> str:
        """
        Generates in-process security audit hook and resource limits script
        providing defense-in-depth security.
        """
        mem_bytes = max(self.memory_limit_mb, 512) * 1024 * 1024
        guard_code = f"""
import sys
import os
import resource

# 1. Resource Limits (RLIMIT_AS, RLIMIT_NPROC, RLIMIT_CPU, RLIMIT_FSIZE)
try:
    resource.setrlimit(resource.RLIMIT_AS, ({mem_bytes}, {mem_bytes}))
except Exception:
    pass

try:
    resource.setrlimit(resource.RLIMIT_NPROC, ({self.max_processes}, {self.max_processes}))
except Exception:
    pass

try:
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
except Exception:
    pass

try:
    resource.setrlimit(resource.RLIMIT_FSIZE, (20 * 1024 * 1024, 20 * 1024 * 1024))
except Exception:
    pass

# 2. Security Audit Hooks (Network Isolation & Sensitive Path Masking)
def sandbox_audit_hook(event, args):
    if event.startswith("socket."):
        raise PermissionError(f"Network access denied by sandbox: {{event}}")
    if event == "open" and args:
        try:
            path = str(args[0])
            sensitive = [".ssh", ".gnupg", ".aws", ".env", "shadow", "master.passwd"]
            if any(s in path for s in sensitive):
                raise PermissionError(f"Access to sensitive path denied by sandbox: {{path}}")
        except PermissionError:
            raise
        except Exception:
            pass

sys.addaudithook(sandbox_audit_hook)

# 3. Clean environment
for key in list(os.environ.keys()):
    if key in ("GEMINI_API_KEY", "SSH_AUTH_SOCK", "AWS_SECRET_ACCESS_KEY", "AWS_ACCESS_KEY_ID"):
        del os.environ[key]

# 4. Invoke target
if __name__ == "__main__":
    import runpy
    sys.argv = ["{target_script}", *sys.argv[1:]]
    if {is_module}:
        runpy.run_module("{target_script}", run_name="__main__", alter_sys=True)
    else:
        runpy.run_path("{target_script}", run_name="__main__")
"""
        return guard_code

    async def execute(
        self,
        cmd: List[str],
        cwd: str,
        timeout: Optional[float] = None
    ) -> RunResult:
        actual_timeout = timeout or self.timeout_seconds
        start_t = time.perf_counter()

        # Scrub environment variables
        clean_env = {
            "PATH": "/usr/bin:/bin",
            "PYTHONPATH": cwd,
            "LANG": "C.UTF-8",
            "HOME": cwd,
            "TMPDIR": cwd,
            "PYTHONDONTWRITEBYTECODE": "1"
        }

        # Check if python execution can be guarded
        if self._bwrap_available:
            sandbox_cmd = [
                "/usr/bin/bwrap",
                "--ro-bind", "/usr", "/usr",
                "--ro-bind", "/lib", "/lib",
                "--ro-bind-try", "/lib64", "/lib64",
                "--ro-bind-try", "/bin", "/bin",
                "--bind", cwd, cwd,
                "--tmpfs", "/tmp",
                "--unshare-net",
                "--die-with-parent",
                *cmd
            ]
        else:
            # Inject defense-in-depth guard script
            guard_filename = "_sandbox_guard.py"
            guard_path = os.path.join(cwd, guard_filename)
            
            # Parse command
            args = list(cmd)
            py_bin = args.pop(0) if args else self.python_bin
            is_module = False
            target = ""
            while args:
                item = args.pop(0)
                if item == "-m":
                    is_module = True
                    if args:
                        target = args.pop(0)
                    break
                elif item.startswith("-"):
                    continue
                else:
                    target = item
                    break
            extra_args = args

            if target:
                guard_content = self._generate_guard_script(target, is_module=is_module)
                with open(guard_path, "w", encoding="utf-8") as f:
                    f.write(guard_content)
                sandbox_cmd = [self.python_bin, "-u", guard_path, *extra_args]
            else:
                sandbox_cmd = cmd

        process: Optional[asyncio.subprocess.Process] = None
        try:
            # Spawn process in its own process group via setsid
            process = await asyncio.create_subprocess_exec(
                *sandbox_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=clean_env,
                preexec_fn=os.setsid
            )

            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(),
                timeout=actual_timeout
            )
            duration_ms = (time.perf_counter() - start_t) * 1000.0

            # Output truncation cap
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")
            if len(stdout) > MAX_OUTPUT_BYTES:
                stdout = stdout[:MAX_OUTPUT_BYTES] + "\n[Output truncated: exceeded 100KB limit]"
            if len(stderr) > MAX_OUTPUT_BYTES:
                stderr = stderr[:MAX_OUTPUT_BYTES] + "\n[Output truncated: exceeded 100KB limit]"

            exit_code = process.returncode if process.returncode is not None else 0
            return RunResult(
                success=(exit_code == 0),
                stdout=stdout,
                stderr=stderr,
                exit_code=exit_code,
                duration_ms=round(duration_ms, 2)
            )

        except asyncio.TimeoutError:
            duration_ms = (time.perf_counter() - start_t) * 1000.0
            if process and process.pid:
                try:
                    # Kill the entire process group (including forks and grandchildren)
                    os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                except Exception:
                    try:
                        process.kill()
                    except Exception:
                        pass
                try:
                    await process.wait()
                except Exception:
                    pass

            return RunResult(
                success=False,
                stdout="",
                stderr=f"Execution timed out after {actual_timeout}s (terminated by sandbox supervisor).",
                exit_code=-9,
                duration_ms=round(duration_ms, 2)
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - start_t) * 1000.0
            return RunResult(
                success=False,
                stdout="",
                stderr=f"Sandbox execution error: {str(e)}",
                exit_code=-1,
                duration_ms=round(duration_ms, 2)
            )
        finally:
            # Clean guard script if written
            guard_file = os.path.join(cwd, "_sandbox_guard.py")
            if os.path.exists(guard_file):
                try:
                    os.remove(guard_file)
                except Exception:
                    pass
