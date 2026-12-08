import re
import time
from typing import Dict, List, Any, Optional

FILLER_PHRASES = [
    "you know",
    "sort of",
    "kind of",
    "i mean",
    "at the end of the day",
    "to be honest"
]

SINGLE_FILLER_WORDS = [
    "um",
    "uh",
    "ah",
    "er",
    "hmm",
    "like",
    "basically",
    "actually",
    "literally",
    "honestly",
    "right"
]

class FillerWordTracker:
    """
    Analyzes spoken candidate transcripts in real time to detect, categorize,
    and score filler words and verbal crutches.
    """
    def __init__(self):
        self.start_time = time.time()
        self.total_words = 0
        self.total_fillers = 0
        self.counts: Dict[str, int] = {word: 0 for word in SINGLE_FILLER_WORDS + FILLER_PHRASES}
        self.timeline: List[Dict[str, Any]] = []
        self._phrase_regexes = [
            (phrase, re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE))
            for phrase in FILLER_PHRASES
        ]
        self._single_regexes = [
            (word, re.compile(rf"\b{re.escape(word)}\b", re.IGNORECASE))
            for word in SINGLE_FILLER_WORDS
        ]

    def process_utterance(self, text: str, rel_time_sec: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Processes a transcript utterance, records matches, and returns newly detected fillers.
        """
        if not text or not text.strip():
            return []

        now_rel = rel_time_sec if rel_time_sec is not None else (time.time() - self.start_time)
        lowered = text.lower()
        cleaned_for_word_count = re.sub(r"[^\w\s]", "", text)
        words_in_turn = len(cleaned_for_word_count.split())
        self.total_words += words_in_turn

        detected_in_turn: List[Dict[str, Any]] = []

        # Check multi-word phrases first
        temp_text = lowered
        for phrase, pattern in self._phrase_regexes:
            matches = list(pattern.finditer(temp_text))
            if matches:
                count = len(matches)
                self.counts[phrase] += count
                self.total_fillers += count
                for m in matches:
                    record = {
                        "word": phrase,
                        "time_sec": round(now_rel, 1),
                        "context": text
                    }
                    self.timeline.append(record)
                    detected_in_turn.append(record)
                # Mask out matched phrase so individual words aren't double counted
                temp_text = pattern.sub(" ", temp_text)

        # Check single words
        for word, pattern in self._single_regexes:
            matches = list(pattern.finditer(temp_text))
            if matches:
                count = len(matches)
                self.counts[word] += count
                self.total_fillers += count
                for m in matches:
                    record = {
                        "word": word,
                        "time_sec": round(now_rel, 1),
                        "context": text
                    }
                    self.timeline.append(record)
                    detected_in_turn.append(record)

        return detected_in_turn

    def get_metrics(self) -> Dict[str, Any]:
        """Calculates aggregate metrics, FPM, and coaching guidance."""
        duration_minutes = max((time.time() - self.start_time) / 60.0, 0.1)
        fpm = self.total_fillers / duration_minutes
        clean_speech_pct = 100.0
        if self.total_words > 0:
            clean_speech_pct = max(0.0, (1.0 - (self.total_fillers / self.total_words)) * 100.0)

        # Sorted breakdown
        breakdown = {k: v for k, v in sorted(self.counts.items(), key=lambda item: item[1], reverse=True) if v > 0}
        top_fillers = [{"word": k, "count": v} for k, v in breakdown.items()]

        # Generate coaching advice
        coaching = []
        if fpm > 5.0:
            coaching.append(
                f"Your filler rate was high ({fpm:.1f} per min). Practice taking deliberate 1-2 second silent pauses before answering questions or shifting topics."
            )
        elif fpm > 2.5:
            coaching.append(
                f"Your filler rate was moderate ({fpm:.1f} per min). Watch out for verbal crutches when thinking through difficult design trade-offs."
            )
        else:
            coaching.append(
                f"Excellent verbal delivery! Your filler rate was very low ({fpm:.1f} per min), demonstrating high composure and professional clarity."
            )

        if top_fillers:
            primary_crutch = top_fillers[0]["word"]
            coaching.append(
                f"Your most frequent verbal crutch was '{primary_crutch}' (used {top_fillers[0]['count']} times). Notice whenever you are about to say '{primary_crutch}' and replace it with a silent breath."
            )

        return {
            "total_fillers": self.total_fillers,
            "total_words": self.total_words,
            "fillers_per_minute": round(fpm, 1),
            "clean_speech_percentage": round(clean_speech_pct, 1),
            "duration_minutes": round(duration_minutes, 1),
            "breakdown": breakdown,
            "top_fillers": top_fillers,
            "coaching_tips": coaching,
            "timeline": self.timeline
        }
