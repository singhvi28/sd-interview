import json
import re
from typing import Any, Dict, List, Optional
from .personas import Persona, get_persona


SENIORITY_RUBRICS = """
==============================
LEVEL CALIBRATION ANCHORS (FAANG BENCHMARK):
- Junior (L3): Relies on interviewer guidance. Builds basic monolithic or CRUD schemas. Basic or absent failure domain coverage.
- Mid-Level (L4): Independently proposes standard multi-tier design (Gateway, App, DB, Cache). Identifies read/write trade-offs but misses edge-case tail latencies or consensus failures.
- Senior (L5): Drives technical requirements proactively. Quantifies bottlenecks with back-of-the-envelope math. Explicitly designs for high availability, partition tolerance (CAP/PACELC), replication lag, and backpressure.
- Staff (L6): System-wide perspective. Multi-region active-active resilience, blast radius containment, cross-datacenter consistency, cost-to-serve economics, and evolutionary migration strategies.

ANTI-GRADE-INFLATION DIRECTIVE:
Do NOT award 'Strong Hire' unless candidate proactively discovered non-trivial failure modes and calculated quantitative resource boundaries.
If critical SPOFs or unhandled data loss exists, verdict MUST NOT exceed 'Lean Hire' or 'Lean No Hire'.
==============================
"""


def validate_report_citations(report_markdown: str) -> Dict[str, Any]:
    """
    Validates grounded evidence citations in an evaluation report.
    Checks for transcript quotations and diagram component references.
    """
    quotes = re.findall(r"\[QUOTE:\s*[\"'](.*?)[\"']\]", report_markdown, re.IGNORECASE)
    components = re.findall(r"\[COMPONENT:\s*[\"'](.*?)[\"']\]", report_markdown, re.IGNORECASE)

    # Extract verdict
    verdict = "Unknown"
    verdict_match = re.search(r"\*\*Overall Verdict\*\*:\s*([A-Za-z ]+)", report_markdown, re.IGNORECASE)
    if verdict_match:
        verdict = verdict_match.group(1).strip()

    return {
        "quotes": quotes,
        "components": components,
        "total_citations": len(quotes) + len(components),
        "has_grounded_evidence": (len(quotes) + len(components)) > 0,
        "verdict": verdict
    }


class InterviewReportGenerator:
    """
    Generates an objective, seniority-calibrated post-interview evaluation report
    with mandatory evidence citations and few-shot rubric anchoring.
    """

    def __init__(self, provider: Any):
        self.provider = provider

    async def generate_report(
        self,
        track: str,
        problem: Dict[str, Any],
        difficulty: str,
        transcript: List[Dict[str, Any]],
        filler_metrics: Dict[str, Any],
        final_diagram_summary: str = "",
        final_code: str = "",
        test_results: str = "",
        persona_id: Optional[str] = None
    ) -> str:
        persona = get_persona(persona_id)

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

        prompt = f"""You are {persona.name}, {persona.title} and Hiring Committee Bar-Raiser at a tier-1 technology company.
The interview for {problem.get('title', 'System Design')} ({track.upper()}) targeting the {difficulty.upper()} level has just concluded.
Review the candidate's complete performance dossier below and generate a rigorous, objective, calibrated Technical Interview Evaluation Report in Markdown format.

{SENIORITY_RUBRICS}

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

MANDATORY EVIDENCE CITATIONS REQUIREMENT:
Every positive feedback bullet and every critical gap bullet MUST cite grounded evidence from the dossier using tags:
- Transcript quote: [QUOTE: "exact candidate or interviewer phrase"]
- Whiteboard / component citation: [COMPONENT: "component or connection name"]
Generic ungrounded assertions without evidence are disallowed.

REPORT FORMATTING REQUIREMENTS:
Generate a detailed markdown report structured with the following exact headers:

# 📋 Technical Interview Evaluation Report: {problem.get('title')}

## 1. Executive Summary & Hiring Recommendation
- **Overall Verdict**: [Strong Hire | Hire | Lean Hire | Lean No Hire | No Hire]
- **Target Seniority Calibration**: Target was {difficulty.upper()}. Did they meet it? What level was demonstrated (Junior / Mid / Senior / Staff)?
- **High-Level Takeaway**: 2-3 sentence executive summary.

## 2. Core Evaluation Rubric (Rating 1-5 Stars ⭐)
Provide a Markdown table with Category, Rating, and Justification (citing evidence):
- **Requirements Clarification & Scope Framing**
- **System Architecture & Component Design (HLD)** OR **Object-Oriented & Class Modeling (LLD)**
- **Data Modeling & Storage (HLD)** OR **Algorithms & Concurrency (LLD)**
- **Scalability, Fault Tolerance & Trade-offs**
- **Artifact Quality (Whiteboard Diagram or Python Code Execution)**
- **Communication, Drive & Verbal Composure**

## 3. Key Strengths
- Bulleted list citing specific evidence [QUOTE: "..."] and [COMPONENT: "..."] demonstrating engineering competence.

## 4. Architectural / Code Gaps & Blind Spots
- Specific failure domains, bottlenecks, race conditions, or unhandled requirements [QUOTE: "..."] / [COMPONENT: "..."] that were missed.

## 5. Verbal Fluency & Communication Coaching
- **Fillers Per Minute (FPM) Rating**: [Excellent (<2) | Good (2-4) | Needs Improvement (>4)]
- **Filler Word Breakdown Table**: Show the counts of crutch words used.
- **Verbal Presence Feedback**: Specific coaching on pacing and composure.

## 6. Ideal Reference Architecture / Code Solution
Provide a brief reference architecture diagram or Python pattern snippet showing how a Staff Engineer would solve this problem.

Make the evaluation constructive, objective, rigorous, and actionable!"""

        report_chunks = []
        async for item in self.provider.send_turn(prompt):
            if item.get("type") == "delta":
                report_chunks.append(item.get("text", ""))
            elif item.get("type") == "result":
                if not report_chunks:
                    report_chunks.append(item.get("response", ""))

        return "".join(report_chunks)
