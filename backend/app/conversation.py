import re
import time
from typing import List, Dict, Any, Optional

INCOMPLETE_PATTERNS = [
    r"\b(and|or|so|because|wait|uh|um)\s*$",
    r"\b(let's see|let me think|hmm)\s*$"
]


class InterviewCoordinator:
    """
    Coordinates candidate turns, transcript tracking, and turn-taking intent filtering.
    """
    def __init__(self):
        self.transcript: List[Dict[str, Any]] = []
        self.start_time = time.time()
        self.is_thinking_mode = False
        self.is_muted = False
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
