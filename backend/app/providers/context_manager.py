import time
from typing import Any, Dict, List, Optional


class RollingContextManager:
    """
    Maintains a rolling window of recent turns and condenses older turns
    into an executive summary once the threshold is crossed (e.g. > 20 turns).
    Prevents token bloat, high TTFT latency, and code repetition.
    """

    def __init__(self, max_turns: int = 20):
        self.max_turns = max_turns
        self.turns: List[Dict[str, Any]] = []
        self.condensed_summary: Optional[str] = None
        self.last_diagram_state: Optional[str] = None
        self.last_code_state: Optional[str] = None

    def add_turn(self, role: str, text: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entry = {
            "role": role,
            "text": text,
            "timestamp": time.time(),
            "metadata": metadata or {}
        }
        self.turns.append(entry)
        if len(self.turns) > self.max_turns:
            self._compress_older_turns()
        return entry

    def _compress_older_turns(self):
        # Split turns: older ones are summarized, recent max_turns // 2 are retained
        keep_count = max(4, self.max_turns // 2)
        older = self.turns[:-keep_count]
        self.turns = self.turns[-keep_count:]

        summary_lines = []
        if self.condensed_summary:
            summary_lines.append(f"Prior Context: {self.condensed_summary}")

        older_summary = "; ".join(
            f"{t['role'].capitalize()}: {t['text'][:120]}"
            for t in older
        )
        summary_lines.append(f"Recent discussion summary: {older_summary}")
        self.condensed_summary = " | ".join(summary_lines)

    def assemble_prompt(
        self,
        candidate_utterance: str,
        diagram_summary: Optional[str] = None,
        code_context: Optional[str] = None
    ) -> str:
        parts = []

        if self.condensed_summary:
            parts.append(f"[PREVIOUS DISCUSSION SUMMARY]\n{self.condensed_summary}\n")

        # Whiteboard diagram context (only if provided and non-empty)
        if diagram_summary and diagram_summary.strip():
            parts.append(f"[CURRENT WHITEBOARD ARCHITECTURE]\n{diagram_summary.strip()}\n")
            self.last_diagram_state = diagram_summary.strip()

        # Code context (only if provided and non-empty)
        if code_context and code_context.strip():
            parts.append(f"[CURRENT CODE IMPLEMENTATION]\n{code_context.strip()}\n")
            self.last_code_state = code_context.strip()

        # Recent conversation turns (exclude the current candidate utterance if it was just appended)
        if self.turns:
            recent_turns = self.turns[-6:]
            if (
                recent_turns
                and recent_turns[-1].get("role") == "candidate"
                and recent_turns[-1].get("text") == candidate_utterance
            ):
                recent_turns = recent_turns[:-1]
            if recent_turns:
                recent_dialogue = "\n".join(
                    f"{t['role'].upper()}: {t['text']}" for t in recent_turns
                )
                parts.append(f"[RECENT TURNS]\n{recent_dialogue}\n")

        parts.append(f"CANDIDATE: {candidate_utterance}")
        return "\n".join(parts)
