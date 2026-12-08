import json
from typing import Dict, Any, List
from .agy_manager import AgySession
from .filler_tracker import FillerWordTracker

class InterviewReportGenerator:
    """
    Generates a calibrated post-interview evaluation report using agy CLI and Gemini 3.8 Flash High.
    """
    def __init__(self, agy_session: AgySession):
        self.agy_session = agy_session

    async def generate_report(
        self,
        track: str,
        problem: Dict[str, Any],
        difficulty: str,
        transcript: List[Dict[str, Any]],
        filler_metrics: Dict[str, Any],
        final_diagram_summary: str = "",
        final_code: str = "",
        test_results: str = ""
    ) -> str:
        """
        Synthesizes the complete session into a structured markdown report.
        """
        # Format transcript lines
        transcript_text = "\n".join(
            f"[{t.get('role', 'speaker').upper()} @ {t.get('timestamp', 0)}s]: {t.get('text', '')}"
            for t in transcript
        )

        filler_summary_str = f"""- Total Fillers Detected: {filler_metrics.get('total_fillers', 0)}
- Total Spoken Words: {filler_metrics.get('total_words', 0)}
- Fillers Per Minute (FPM): {filler_metrics.get('fillers_per_minute', 0.0)}
- Clean Speech Percentage: {filler_metrics.get('clean_speech_percentage', 100.0)}%
- Top Filler Words Breakdown: {json.dumps(filler_metrics.get('breakdown', {}), indent=2)}
- Interview Duration: {filler_metrics.get('duration_minutes', 0)} minutes"""

        prompt = f"""You are the Staff Technical Bar Raiser & Hiring Committee Lead at a tier-1 technology company.
The interview for {problem.get('title', 'System Design')} ({track.upper()}) targeting the {difficulty.upper()} level has just concluded.
Review the candidate's complete performance dossier below and generate a thorough, rigorous, publication-ready Technical Interview Evaluation Report in Markdown format.

==============================
INTERVIEW SPECIFICATIONS:
Track: {track.upper()}
Problem: {problem.get('title')}
Target Difficulty Level: {difficulty.upper()}
Problem Summary: {problem.get('summary')}
==============================

==============================
FULL INTERVIEW TRANSCRIPT:
{transcript_text if transcript_text.strip() else "(No verbal dialogue recorded)"}
==============================

==============================
CANDIDATE'S WORK ARTIFACTS:
"""
        if track.upper() == "HLD":
            prompt += f"""Whiteboard Architectural Elements:
{final_diagram_summary if final_diagram_summary.strip() else "(Whiteboard was empty or not submitted)"}
"""
        else:
            prompt += f"""Final Python 3 Code:
```python
{final_code if final_code.strip() else "# No code submitted"}
```

Unit Test Run Results:
{test_results if test_results.strip() else "(No unit test execution recorded)"}
"""

        prompt += f"""==============================
VERBAL DELIVERY & FILLER WORD METRICS:
{filler_summary_str}
==============================

REPORT FORMATTING REQUIREMENTS:
Generate a detailed markdown report structured with the following exact headers:

# 📋 Technical Interview Evaluation Report: {problem.get('title')}

## 1. Executive Summary & Hiring Recommendation
- **Overall Verdict**: [Strong Hire | Hire | Lean Hire | Lean No Hire | No Hire]
- **Target Seniority Calibration**: Did the candidate perform at the requested level ({difficulty.upper()})? What level did their output actually demonstrate?
- **High-Level Takeaway**: 2-3 sentence executive summary.

## 2. Core Evaluation Rubric (Rating 1-5 Stars ⭐)
Provide a Markdown table with Category, Rating, and Justification:
- **Requirements Clarification & Scope Framing**
- **System Architecture & Component Design (HLD)** OR **Object-Oriented & Class Modeling (LLD)**
- **Data Modeling & Storage (HLD)** OR **Algorithms & Concurrency (LLD)**
- **Scalability, Fault Tolerance & Trade-offs**
- **Artifact Quality (Whiteboard Diagram or Python Code Execution)**
- **Communication, Drive & Verbal Composure**

## 3. Key Strengths
- Bulleted list citing specific things the candidate did well during the interview.

## 4. Architectural / Code Gaps & Blind Spots
- Specific failure domains, bottlenecks, race conditions, or unhandled requirements that were overlooked.

## 5. Verbal Fluency & Communication Coaching
- **Fillers Per Minute (FPM) Rating**: [Excellent (<2) | Good (2-4) | Needs Improvement (>4)]
- **Filler Word Breakdown Table**: Show the counts of crutch words used (e.g., um, like, basically).
- **Verbal Presence Feedback**: Specific coaching on pausing, pacing, and eliminating filler phrases.

## 6. Ideal Reference Architecture / Code Solution
Provide a brief reference architecture diagram or Python design pattern snippet demonstrating how a Staff Engineer would solve this problem.

Make the evaluation constructive, objective, rigorous, and actionable!"""

        report_chunks = []
        async for item in self.agy_session.send_turn(prompt):
            if item.get("type") == "delta":
                report_chunks.append(item.get("text", ""))
            elif item.get("type") == "result":
                if not report_chunks:
                    report_chunks.append(item.get("response", ""))

        return "".join(report_chunks)
