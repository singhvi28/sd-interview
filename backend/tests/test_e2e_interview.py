import unittest
import asyncio
from app.agy_manager import AgySession
from app.filler_tracker import FillerWordTracker
from app.conversation import InterviewCoordinator
from app.report_generator import InterviewReportGenerator
from app.problems import get_hld_problem, build_hld_interviewer_prompt

class TestE2EInterviewFlow(unittest.TestCase):
    def test_full_session_flow(self):
        async def run_flow():
            problem = get_hld_problem("rate_limiter")
            difficulty = "senior"

            agy = AgySession(model="gemini-3.8-flash-high")
            await agy.start()

            filler_tracker = FillerWordTracker()
            coord = InterviewCoordinator(agy, filler_tracker)
            report_gen = InterviewReportGenerator(agy)

            # 1. Initial Greeting
            initial_prompt = build_hld_interviewer_prompt(problem, difficulty)
            greeting_chunks = []
            async for chunk in agy.send_turn(initial_prompt):
                if chunk["type"] == "delta":
                    greeting_chunks.append(chunk["text"])
                elif chunk["type"] == "result" and not greeting_chunks:
                    greeting_chunks.append(chunk["response"])

            greeting = "".join(greeting_chunks)
            self.assertTrue(len(greeting) > 0)
            coord.add_transcript_entry("interviewer", greeting)

            # 2. Candidate Candidate question
            candidate_text = "What is the expected peak QPS and latency SLA for this rate limiter?"
            filler_tracker.process_utterance(candidate_text)
            coord.add_transcript_entry("candidate", candidate_text)

            prompt_to_agy = coord.format_candidate_prompt_with_context(
                candidate_text,
                diagram_summary="Whiteboard: 1 Client, 1 API Gateway"
            )

            resp_chunks = []
            async for chunk in agy.send_turn(prompt_to_agy):
                if chunk["type"] == "delta":
                    resp_chunks.append(chunk["text"])
                elif chunk["type"] == "result" and not resp_chunks:
                    resp_chunks.append(chunk["response"])

            resp = "".join(resp_chunks)
            self.assertTrue(len(resp) > 0)
            coord.add_transcript_entry("interviewer", resp)

            # 3. Candidate in Thinking Mode (Testing Turn-Taking Gatekeeper & Filler Tracker)
            coord.is_thinking_mode = True
            thinking_text = "Um, basically if we have 500,000 QPS, like, we need a distributed Redis cluster, you know?"
            detected = filler_tracker.process_utterance(thinking_text)
            self.assertTrue(coord.should_suppress_ai_turn(thinking_text))
            self.assertTrue(filler_tracker.total_fillers >= 3)

            # 4. End Interview & Generate Report
            metrics = filler_tracker.get_metrics()
            self.assertTrue(metrics["total_fillers"] >= 3)
            self.assertTrue(metrics["fillers_per_minute"] > 0)

            report_md = await report_gen.generate_report(
                track="hld",
                problem=problem,
                difficulty=difficulty,
                transcript=coord.transcript,
                filler_metrics=metrics,
                final_diagram_summary="Client -> API Gateway -> Distributed Rate Limiter -> Redis Cluster",
                final_code=""
            )

            self.assertTrue("Evaluation Report" in report_md or "Hiring Recommendation" in report_md or "Verdict" in report_md)
            self.assertTrue("Fillers" in report_md or "FPM" in report_md or "Verbal" in report_md)

            await agy.terminate()

        asyncio.run(run_flow())

if __name__ == "__main__":
    unittest.main()
