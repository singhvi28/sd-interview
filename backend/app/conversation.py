import re
import time
from typing import List, Dict, Any, Optional
from .agy_manager import AgySession
from .filler_tracker import FillerWordTracker

HANDOFF_PATTERNS = [
    r"\?",
    r"\bwhat do you think\b",
    r"\bhow does that sound\b",
    r"\bdoes this look good\b",
    r"\bdoes that make sense\b",
    r"\bshould we\b",
    r"\bcan we assume\b",
    r"\bi am done\b",
    r"\bi'm done\b",
    r"\bmoving on to\b",
    r"\bready to move\b",
    r"\bover to you\b",
    r"\blet me know\b"
]

INCOMPLETE_PATTERNS = [
    r"\b(and|or|so|because|wait|uh|um)\s*$",
    r"\b(let's see|let me think|hmm)\s*$"
]

class InterviewCoordinator:
    """
    Coordinates candidate turns, turn-taking intent filtering,
    context enrichment (diagram/code), and agy CLI interaction.
    """
    def __init__(self, agy_session: AgySession, filler_tracker: FillerWordTracker):
        self.agy_session = agy_session
        self.filler_tracker = filler_tracker
        self.transcript: List[Dict[str, Any]] = []
        self.start_time = time.time()
        self.is_thinking_mode = False
        self.is_muted = False
        self._handoff_regexes = [re.compile(p, re.IGNORECASE) for p in HANDOFF_PATTERNS]
        self._incomplete_regexes = [re.compile(p, re.IGNORECASE) for p in INCOMPLETE_PATTERNS]

    def add_transcript_entry(self, role: str, text: str, metadata: Optional[Dict[str, Any]] = None):
        entry = {
            "role": role,
            "text": text,
            "timestamp": round(time.time() - self.start_time, 1),
            "metadata": metadata or {}
        }
        self.transcript.append(entry)
        return entry

    def is_explicit_handoff(self, text: str) -> bool:
        """Checks if the candidate explicitly prompted the interviewer."""
        stripped = text.strip()
        if not stripped:
            return False
        # If it ends with question mark
        if stripped.endswith("?"):
            return True
        for pattern in self._handoff_regexes:
            if pattern.search(stripped):
                return True
        return False

    def is_likely_incomplete(self, text: str) -> bool:
        """Checks if the candidate trailed off mid-thought."""
        stripped = text.strip()
        for pattern in self._incomplete_regexes:
            if pattern.search(stripped):
                return True
        return False

    def should_suppress_ai_turn(self, candidate_text: str) -> bool:
        """
        Determines whether the AI should remain quiet to prevent unhelpful interruptions.
        """
        if self.is_thinking_mode:
            return True
        if self.is_likely_incomplete(candidate_text):
            return True
        return False

    def format_candidate_prompt_with_context(
        self,
        candidate_text: str,
        diagram_summary: Optional[str] = None,
        code_context: Optional[str] = None
    ) -> str:
        """
        Enriches candidate's spoken turn with current visual whiteboard or code context.
        """
        prompt_parts = []
        if diagram_summary and diagram_summary.strip():
            prompt_parts.append(f"[CANDIDATE'S WHITEBOARD CURRENT STATE]\n{diagram_summary.strip()}\n")
        if code_context and code_context.strip():
            prompt_parts.append(f"[CANDIDATE'S CURRENT PYTHON CODE]\n{code_context.strip()}\n")

        prompt_parts.append(f"Candidate: {candidate_text}")
        return "\n".join(prompt_parts)
