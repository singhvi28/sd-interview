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
    "right",
    "well"
]

class FillerWordTracker:
    """
    Analyzes spoken candidate transcripts in real time with contextual disambiguation
    and active candidate speaking-time normalization.
    """
    def __init__(self):
        self.start_time = time.time()
        self.active_speaking_seconds: float = 0.0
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

    def _is_contextual_filler(self, word: str, match: re.Match, text: str) -> bool:
        """
        Syntactic disambiguation to filter false positives for polysemous words:
        - 'like': distinguishes filler hedge from comparative prepositions and verbs.
        - 'right': distinguishes terminal confirmation crutch from adjectives and adverbs.
        - 'well': distinguishes discourse hedge starter from adverbs of quality.
        - 'actually': distinguishes filler crutch from factual verb modification.
        """
        start, end = match.start(), match.end()
        preceding = text[:start].strip().lower()
        following = text[end:].strip().lower()

        # Pure vocalized disfluencies are always fillers
        if word in ("um", "uh", "ah", "er", "hmm"):
            return True

        if word == "right":
            # False positive: Adjectives: "the right shard", "a right approach", "this right tool"
            if re.search(r"\b(the|a|this|that|your|our|their|an)\s+$", preceding):
                return False
            # False positive: Temporal / adverbial: "right now", "right here", "right away", "right after", "right before"
            if re.search(r"^(now|here|away|after|before)\b", following):
                return False
            # False positive: Spatial directions: "on the right", "turn right", "right hand", "right side"
            if re.search(r"^(side|hand|direction)\b", following) or re.search(r"\b(to\s+the|on\s+the|turn)\s+$", preceding):
                return False
            # False positive: Idioms: "all right", "that's right"
            if re.search(r"\b(all|that'?s)\s+$", preceding):
                return False

            # True filler: Terminal confirmation check (e.g. "... right?", "..., right", "... right.")
            if re.search(r"[,\.\?!]$", text[:start].rstrip()) or text[:start].rstrip().endswith(","):
                return True
            if re.search(r"^[,\.\?!]", text[end:].lstrip()) or not following:
                return True
            return False

        if word == "like":
            # True filler: Explicit hesitation comma after 'like': "like, we can..."
            if text[end:].lstrip().startswith(","):
                return True
            # True filler: Explicit hesitation comma before 'like': "...it is, like, a..."
            if text[:start].rstrip().endswith(","):
                # Exception: "a cache, like Redis" where it's followed by a capitalized proper noun
                following_orig = text[end:].lstrip()
                if following_orig and following_orig[0].isupper() and not following_orig.startswith("I "):
                    return False
                return True
            # True filler: Adjacent to vocalized disfluencies: "like uh", "uh like"
            if re.search(r"^(uh|um|er|ah|you know|basically)\b", following):
                return True
            if re.search(r"\b(uh|um|er|ah|well)\s+$", preceding):
                return True

            # False positive: Verbs of perception: "looks like", "sounds like", "feels like", "seems like", "acted like"
            if re.search(r"\b(look|looks|looked|sound|sounds|sounded|feel|feels|felt|seem|seems|seemed|act|acts|acted)\s+$", preceding):
                return False
            # False positive: Indefinite pronouns / comparison: "something like", "anything like", "nothing like", "much like", "just like"
            if re.search(r"\b(something|anything|nothing|much|more|just|things)\s+$", preceding):
                return False
            # False positive: Preference verbs: "would like", "should like", "i like", "we like"
            if re.search(r"\b(would|should|i|we|they|users?)\s+$", preceding):
                return False
            # False positive: Architectural categories: "databases like", "cache like", "systems like", "tools like"
            if re.search(r"\b(databases?|caches?|systems?|tools?|services?|patterns?|protocols?|technologies?|frameworks?|brokers?|engines?)\s+$", preceding):
                return False
            # False positive: Comparative noun phrases: "like a B-tree", "like an LSM tree", "like the primary"
            if re.search(r"^(a|an|the)\s+[a-z0-9_-]+", following):
                return False
            # False positive: Proper noun / technology comparison: "like Redis", "like Kafka", "like Postgres"
            following_orig = text[end:].lstrip()
            if following_orig and following_orig[0].isupper() and not following_orig.startswith("I "):
                return False

            # True filler: Sentence-starter without comparison context: "Like we could shard..."
            if not preceding or re.search(r"[\.\?!]\s*$", preceding):
                return True

            return False

        if word == "well":
            # False positive: Adverbs modifying performance: "scales well", "works well", "performs well", "runs well"
            if re.search(r"\b(scales?|scaled|scaling|works?|worked|working|performs?|performed|performing|handles?|handled|handling|fits?|fitted|fitting|does|did|done)\s+$", preceding):
                return False
            # False positive: Degree adverbs: "as well", "very well", "pretty well", "quite well", "fairly well"
            if re.search(r"\b(as|very|pretty|quite|fairly|reasonably|equally|so)\s+$", preceding):
                return False
            # False positive: Compound adjectives: "well-known", "well designed", "well structured"
            if re.search(r"^(known|defined|designed|structured|architected|tested)\b", following):
                return False

            # True filler: Leading discourse starter / hesitation
            if not preceding or re.search(r"[\.\?!]\s*$", preceding) or text[:start].rstrip().endswith(","):
                return True
            return False

        if word == "actually":
            # False positive: Modifying factual action/verb: "it actually fails over", "it actually stores"
            if re.search(r"^(fails?|failed|failing|works?|worked|working|stores?|stored|storing|handles?|handled|handling|runs?|ran|running|implements?|implemented|has|have|had|is|are|was|were|does|did)\b", following):
                return False
            # True filler: Leading hedge or pause-surrounded
            if not preceding or re.search(r"[\.\?!]\s*$", preceding) or text[:start].rstrip().endswith(",") or text[end:].lstrip().startswith(","):
                return True
            if re.search(r"\b(um|uh|well|like)\s+$", preceding) or re.search(r"^(um|uh|like)\b", following):
                return True
            return True

        if word in ("basically", "literally", "honestly"):
            return True

        return True

    def process_utterance(
        self,
        text: str,
        rel_time_sec: Optional[float] = None,
        duration_sec: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Processes a transcript utterance, records matches with contextual filtering,
        and accumulates active candidate speaking time.
        """
        if not text or not text.strip():
            return []

        now_rel = rel_time_sec if rel_time_sec is not None else (time.time() - self.start_time)
        lowered = text.lower()
        cleaned_for_word_count = re.sub(r"[^\w\s]", "", text)
        words_in_turn = len(cleaned_for_word_count.split())
        self.total_words += words_in_turn

        # Accumulate active candidate speaking duration
        if duration_sec is not None and duration_sec > 0:
            self.active_speaking_seconds += duration_sec
        elif words_in_turn > 0:
            # Estimate assuming ~140 WPM (~2.33 words/sec) with 0.6s floor per turn
            self.active_speaking_seconds += max(words_in_turn / 2.33, 0.6)

        detected_in_turn: List[Dict[str, Any]] = []

        # Check multi-word phrases first
        temp_text = text
        for phrase, pattern in self._phrase_regexes:
            matches = list(pattern.finditer(temp_text))
            for m in matches:
                # Disambiguate "you know" when preceded by "do/did/does/would you know"
                if phrase == "you know":
                    prec = temp_text[:m.start()].strip().lower()
                    if re.search(r"\b(do|did|does|would)\s+$", prec):
                        continue

                self.counts[phrase] += 1
                self.total_fillers += 1
                record = {
                    "word": phrase,
                    "time_sec": round(now_rel, 1),
                    "context": text
                }
                self.timeline.append(record)
                detected_in_turn.append(record)

            # Mask out matched phrases with whitespace to preserve string offsets
            if matches:
                temp_text = pattern.sub(lambda m: " " * (m.end() - m.start()), temp_text)

        # Check single words with contextual disambiguation
        for word, pattern in self._single_regexes:
            matches = list(pattern.finditer(temp_text))
            for m in matches:
                if not self._is_contextual_filler(word, m, temp_text):
                    continue

                self.counts[word] += 1
                self.total_fillers += 1
                record = {
                    "word": word,
                    "time_sec": round(now_rel, 1),
                    "context": text
                }
                self.timeline.append(record)
                detected_in_turn.append(record)

        return detected_in_turn

    def get_metrics(self) -> Dict[str, Any]:
        """Calculates aggregate metrics, FPM normalized to active speaking time, and coaching guidance."""
        # Normalize by active candidate speaking minutes (minimum 0.1 min / 6 sec floor to prevent division by zero)
        active_minutes = max(self.active_speaking_seconds / 60.0, 0.1)
        fpm = self.total_fillers / active_minutes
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
                f"Your filler rate was high ({fpm:.1f} per min of speaking time). Practice taking deliberate 1-2 second silent pauses before answering questions or shifting topics."
            )
        elif fpm > 2.5:
            coaching.append(
                f"Your filler rate was moderate ({fpm:.1f} per min of speaking time). Watch out for verbal crutches when thinking through difficult design trade-offs."
            )
        else:
            coaching.append(
                f"Excellent verbal delivery! Your filler rate was very low ({fpm:.1f} per min of speaking time), demonstrating high composure and professional clarity."
            )

        if top_fillers:
            primary_crutch = top_fillers[0]["word"]
            coaching.append(
                f"Your most frequent verbal crutch was '{primary_crutch}' (used {top_fillers[0]['count']} times). Notice whenever you are about to say '{primary_crutch}' and replace it with a silent breath."
            )

        return {
            "total_fillers": self.total_fillers,
            "total_words": self.total_words,
            "active_speaking_seconds": round(self.active_speaking_seconds, 1),
            "active_speaking_minutes": round(active_minutes, 2),
            "fillers_per_minute": round(fpm, 1),
            "clean_speech_percentage": round(clean_speech_pct, 1),
            "duration_minutes": round(active_minutes, 2),
            "breakdown": breakdown,
            "top_fillers": top_fillers,
            "coaching_tips": coaching,
            "timeline": self.timeline
        }
