import asyncio
import unittest
from app.report_generator import InterviewReportGenerator, validate_report_citations
from app.providers.fake_provider import FakeProvider


class TestEvaluator(unittest.TestCase):

    def test_validate_report_citations(self):
        sample_report = """
# 📋 Technical Interview Evaluation Report: Distributed Rate Limiter

## 1. Executive Summary & Hiring Recommendation
- **Overall Verdict**: Strong Hire
- **Target Seniority Calibration**: Candidate demonstrated Senior (L5) capabilities.

## 3. Key Strengths
- Proactively defined rate limiting algorithm: [QUOTE: "We will use Redis sorted sets to track rolling timestamp sliding windows"].
- Correctly placed caching tier: [COMPONENT: "Redis Cluster"].

## 4. Architectural Gaps & Blind Spots
- Did not configure circuit breaker: [COMPONENT: "Kong API Gateway"].
"""
        citations = validate_report_citations(sample_report)
        self.assertTrue(citations["has_grounded_evidence"])
        self.assertEqual(len(citations["quotes"]), 1)
        self.assertEqual(len(citations["components"]), 2)
        self.assertEqual(citations["verdict"], "Strong Hire")

    def test_report_generation(self):
        async def run_test():
            canned_report = """
# 📋 Technical Interview Evaluation Report: Rate Limiter
## 1. Executive Summary & Hiring Recommendation
- **Overall Verdict**: Hire
- **Target Seniority Calibration**: Mid (L4)
## 3. Key Strengths
- Solid scoping: [QUOTE: "What is the peak write QPS?"]
"""
            fake_provider = FakeProvider(responses=[canned_report])
            gen = InterviewReportGenerator(fake_provider)

            res = await gen.generate_report(
                track="hld",
                problem={"title": "Rate Limiter", "summary": "Design a distributed rate limiter"},
                difficulty="senior",
                transcript=[
                    {"role": "interviewer", "text": "Welcome", "timestamp": 0},
                    {"role": "candidate", "text": "What is the peak write QPS?", "timestamp": 5}
                ],
                filler_metrics={"total_fillers": 1, "fillers_per_minute": 0.5}
            )

            self.assertIn("Rate Limiter", res)
            citations = validate_report_citations(res)
            self.assertTrue(citations["has_grounded_evidence"])
            self.assertEqual(citations["verdict"], "Hire")

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
