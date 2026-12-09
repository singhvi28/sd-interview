import asyncio
import json
import logging
import os
from typing import AsyncGenerator, Optional, Dict, Any
from .config import AGY_BIN, DEFAULT_MODEL, DEFAULT_EFFORT

logger = logging.getLogger("agy_manager")
logger.setLevel(logging.INFO)

class AgySession:
    """
    Manages an interactive, multi-turn agy CLI session via the bidirectional stream-json protocol.
    """
    def __init__(self, model: str = DEFAULT_MODEL, effort: str = DEFAULT_EFFORT, working_dir: Optional[str] = None):
        self.model = model
        self.effort = effort
        self.working_dir = working_dir or os.getcwd()
        self.process: Optional[asyncio.subprocess.Process] = None
        self.conversation_id: Optional[str] = None
        self._is_ready = asyncio.Event()
        self._current_queue: Optional[asyncio.Queue] = None
        self._reader_task: Optional[asyncio.Task] = None
        self._is_active = False

    async def start(self):
        """Starts the agy process in stream-json mode."""
        cmd = [
            AGY_BIN,
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            "--print", "",
            "--model", self.model,
            "--sandbox",
            "--disable-slash-commands",
        ]
        if self.effort and not any(self.model.endswith(f"-{e}") for e in ["low", "medium", "high", "xhigh", "max"]):
            cmd.extend(["--effort", self.effort])
        logger.info(f"Launching agy process: {' '.join(cmd)}")
        self.process = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.working_dir
        )
        self._is_active = True
        self._reader_task = asyncio.create_task(self._read_stdout())
        # Wait up to 30 seconds for initial init event
        try:
            await asyncio.wait_for(self._is_ready.wait(), timeout=30.0)
            logger.info(f"agy session ready. Conversation ID: {self.conversation_id}")
        except asyncio.TimeoutError:
            logger.warning("Timed out waiting for init event from agy, proceeding anyway.")

    async def _read_stdout(self):
        """Background task reading NDJSON events from agy stdout."""
        try:
            while self._is_active and self.process and self.process.stdout:
                line = await self.process.stdout.readline()
                if not line:
                    break
                decoded = line.decode("utf-8").strip()
                if not decoded:
                    continue
                try:
                    event_data = json.loads(decoded)
                    await self._handle_event(event_data)
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to decode NDJSON line: {decoded} (Error: {e})")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Error in agy stdout reader: {e}", exc_info=True)
        finally:
            self._is_active = False

    async def _handle_event(self, data: Dict[str, Any]):
        event_type = data.get("event")
        if event_type == "init":
            self.conversation_id = data.get("conversation_id")
            self._is_ready.set()
        elif event_type == "step_update":
            step = data.get("step_update", {})
            delta = step.get("text_delta")
            if delta and self._current_queue:
                await self._current_queue.put({"type": "delta", "text": delta})
        elif event_type == "result":
            res = data.get("result", {})
            if self._current_queue:
                await self._current_queue.put({
                    "type": "result",
                    "response": res.get("response", ""),
                    "status": res.get("status", "SUCCESS"),
                    "usage": res.get("usage", {})
                })
        elif event_type == "error":
            if self._current_queue:
                await self._current_queue.put({
                    "type": "error",
                    "error": data.get("error", "Unknown error from agy")
                })

    async def send_turn(self, prompt: str) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Sends a user prompt to agy and yields streaming tokens, then finishes with the final result.
        """
        if not self._is_active or not self.process or not self.process.stdin:
            raise RuntimeError("agy session is not active")

        self._current_queue = asyncio.Queue()
        message_payload = {
            "event": "user",
            "message": {
                "content": prompt
            }
        }
        encoded = json.dumps(message_payload) + "\n"
        self.process.stdin.write(encoded.encode("utf-8"))
        await self.process.stdin.drain()

        try:
            while True:
                item = await self._current_queue.get()
                yield item
                if item.get("type") in ("result", "error"):
                    break
        finally:
            self._current_queue = None

    async def terminate(self):
        """Terminates the agy session and cleans up resources."""
        self._is_active = False
        if self._reader_task and not self._reader_task.done():
            self._reader_task.cancel()
            try:
                await self._reader_task
            except asyncio.CancelledError:
                pass
        if self.process:
            try:
                if self.process.stdin and not self.process.stdin.is_closing():
                    self.process.stdin.close()
                self.process.terminate()
                await asyncio.wait_for(self.process.wait(), timeout=2.0)
            except Exception:
                try:
                    self.process.kill()
                    await self.process.wait()
                except Exception:
                    pass
            self.process = None
        logger.info("agy session terminated.")
