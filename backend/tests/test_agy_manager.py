import os
import unittest
import asyncio
from app.agy_manager import AgySession


@unittest.skipUnless(
    os.getenv("RUN_LIVE_AGY_TESTS") == "1",
    "Skipped live agy CLI subprocess test (set RUN_LIVE_AGY_TESTS=1 to run)"
)
class TestAgySession(unittest.TestCase):
    def test_session_lifecycle(self):
        async def run():
            session = AgySession(model="gemini-3.8-flash-high")
            await session.start()
            self.assertIsNotNone(session.conversation_id)

            deltas = []
            final_resp = None
            async for chunk in session.send_turn("Say exactly: PONG_TEST"):
                if chunk["type"] == "delta":
                    deltas.append(chunk["text"])
                elif chunk["type"] == "result":
                    final_resp = chunk["response"]

            full = "".join(deltas)
            self.assertTrue("PONG_TEST" in full or (final_resp and "PONG_TEST" in final_resp))
            await session.terminate()

        asyncio.run(run())

if __name__ == "__main__":
    unittest.main()
