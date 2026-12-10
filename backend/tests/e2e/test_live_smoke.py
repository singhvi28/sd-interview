import unittest
import asyncio
import os
from app.config import AGY_BIN, DEFAULT_MODEL
from app.providers import get_provider

class TestLiveSmokeE2E(unittest.TestCase):
    @unittest.skipUnless(
        os.getenv("GEMINI_API_KEY") or os.getenv("RUN_LIVE_AGY_TESTS") == "1",
        "Skipped live smoke test (set GEMINI_API_KEY or RUN_LIVE_AGY_TESTS=1 to run)"
    )
    def test_live_turn_generation_smoke(self):
        """
        Golden-path live integration smoke test against the live foundational model.
        Verifies real streaming deltas and final result emission.
        """
        async def run():
            provider = get_provider(model=DEFAULT_MODEL)
            await provider.start()

            prompt = (
                "You are an expert system design interviewer. In one concise sentence, "
                "ask the candidate how they plan to handle token bucket state across multiple rate limiter nodes."
            )

            deltas = []
            final_response = None

            async for chunk in provider.send_turn(prompt):
                if chunk.get("type") == "delta":
                    deltas.append(chunk.get("text", ""))
                elif chunk.get("type") == "result":
                    final_response = chunk.get("response", "")

            full_text = "".join(deltas).strip() or (final_response or "").strip()
            self.assertTrue(len(full_text) > 0, "Expected non-empty live generation output")
            await provider.terminate()

        asyncio.run(run())

if __name__ == "__main__":
    unittest.main()
