import asyncio
import os
import unittest
from app.config import DEFAULT_MODEL, GEMINI_MODEL
from app.providers.base import LLMProvider
from app.providers.fake_provider import FakeProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.context_manager import RollingContextManager
from app.providers import get_provider


class TestProviders(unittest.TestCase):
    def test_fake_provider_contract(self):
        async def run_test():
            provider = FakeProvider(
                responses=["Hello Candidate! Welcome.", "That architecture looks solid."],
                chunk_size=5,
                delay_seconds=0.001
            )
            self.assertIsInstance(provider, LLMProvider)
            await provider.start()

            # First turn
            deltas = []
            final_res = None
            async for chunk in provider.send_turn("Initial greeting"):
                if chunk["type"] == "delta":
                    deltas.append(chunk["text"])
                elif chunk["type"] == "result":
                    final_res = chunk["response"]

            self.assertEqual("".join(deltas), "Hello Candidate! Welcome.")
            self.assertEqual(final_res, "Hello Candidate! Welcome.")

            # Second turn
            deltas_2 = []
            async for chunk in provider.send_turn("Here is my design"):
                if chunk["type"] == "delta":
                    deltas_2.append(chunk["text"])

            self.assertEqual("".join(deltas_2), "That architecture looks solid.")
            await provider.terminate()

        asyncio.run(run_test())

    def test_context_manager_rolling_compression(self):
        cm = RollingContextManager(max_turns=6)

        # Add 10 turns
        for i in range(10):
            role = "candidate" if i % 2 == 0 else "interviewer"
            cm.add_turn(role, f"Message turn {i} discussing component {i}")

        # Assert older turns were compressed
        self.assertIsNotNone(cm.condensed_summary)
        self.assertIn("Prior Context", cm.condensed_summary or "")
        self.assertLessEqual(len(cm.turns), 6)

        # Assemble prompt with diagram and code
        prompt = cm.assemble_prompt(
            candidate_utterance="How do we scale this layer?",
            diagram_summary="API Gateway -> Redis -> Workers",
            code_context="def process_job(): pass"
        )
        self.assertIn("[PREVIOUS DISCUSSION SUMMARY]", prompt)
        self.assertIn("[CURRENT WHITEBOARD ARCHITECTURE]", prompt)
        self.assertIn("API Gateway -> Redis -> Workers", prompt)
        self.assertIn("[CURRENT CODE IMPLEMENTATION]", prompt)
        self.assertIn("def process_job(): pass", prompt)
        self.assertIn("CANDIDATE: How do we scale this layer?", prompt)

    def test_provider_factory(self):
        fake = get_provider("fake")
        self.assertIsInstance(fake, FakeProvider)

        # Env variable override
        os.environ["USE_FAKE_LLM"] = "1"
        auto_fake = get_provider()
        self.assertIsInstance(auto_fake, FakeProvider)
        del os.environ["USE_FAKE_LLM"]

    def test_gemini_provider_maps_default_model_alias(self):
        prev_key = os.environ.get("GEMINI_API_KEY")
        prev_default = os.environ.get("DEFAULT_MODEL")
        try:
            os.environ["GEMINI_API_KEY"] = "test-key"
            os.environ.pop("DEFAULT_MODEL", None)

            # Passing DEFAULT_MODEL (agy alias) should resolve to GEMINI_MODEL for GeminiProvider
            gemini = get_provider(model=DEFAULT_MODEL)
            self.assertIsInstance(gemini, GeminiProvider)
            self.assertEqual(gemini.model, GEMINI_MODEL)

            # Explicit Gemini model name should be preserved
            custom = get_provider(model="gemini-2.5-pro")
            self.assertIsInstance(custom, GeminiProvider)
            self.assertEqual(custom.model, "gemini-2.5-pro")
        finally:
            if prev_key is not None:
                os.environ["GEMINI_API_KEY"] = prev_key
            else:
                os.environ.pop("GEMINI_API_KEY", None)
            if prev_default is not None:
                os.environ["DEFAULT_MODEL"] = prev_default
            else:
                os.environ.pop("DEFAULT_MODEL", None)


if __name__ == "__main__":
    unittest.main()
