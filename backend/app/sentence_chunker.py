import re
from typing import List, Optional

# Abbreviations that shouldn't trigger a sentence split
ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "vs.", "dr.", "mr.", "mrs.", "ms.", "prof.",
    "inc.", "ltd.", "co.", "approx.", "dept.", "fig.", "no."
}

# Regex to match sentence end: punctuation followed by space or end of string
PUNCTUATION_SPLIT_REGEX = re.compile(r"([.!?]+)([\s\n]+|$)")


class SentenceChunker:
    """
    Incremental sentence buffer for low-latency streaming text-to-speech.
    Accumulates token deltas and yields complete sentences as soon as punctuation
    boundaries are detected (< 800ms time-to-first-audio).
    """

    def __init__(self, min_sentence_length: int = 15):
        self.min_sentence_length = min_sentence_length
        self.buffer = ""
        self.emitted_sentences: List[str] = []

    def add_delta(self, delta: str) -> List[str]:
        """
        Adds a token delta and extracts any completed sentences.
        """
        self.buffer += delta
        completed: List[str] = []

        while True:
            found_split = False
            for match in PUNCTUATION_SPLIT_REGEX.finditer(self.buffer):
                punct_end = match.end(1)
                candidate = self.buffer[:punct_end].strip()
                rest = self.buffer[match.end():]

                # Check if this candidate ends with a known abbreviation
                words = candidate.split()
                last_word = words[-1].lower() if words else ""
                if last_word in ABBREVIATIONS and len(candidate) < 120:
                    continue

                # Check minimum length to avoid chopping standalone numbers or initials
                if len(candidate) < self.min_sentence_length and rest:
                    continue

                completed.append(candidate)
                self.emitted_sentences.append(candidate)
                self.buffer = rest
                found_split = True
                break

            if not found_split:
                break

        return completed

    def flush(self) -> Optional[str]:
        """
        Flushes any remaining text in the buffer as the final sentence chunk.
        """
        remaining = self.buffer.strip()
        self.buffer = ""
        if remaining:
            self.emitted_sentences.append(remaining)
            return remaining
        return None

    def reset(self):
        self.buffer = ""
        self.emitted_sentences = []
