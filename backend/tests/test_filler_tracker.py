import unittest
import time
from app.filler_tracker import FillerWordTracker

class TestFillerWordTracker(unittest.TestCase):
    def test_detection_single_words_and_contextual_disambiguation(self):
        tracker = FillerWordTracker()
        # In this utterance:
        # - "Um" is disfluency -> TRUE filler
        # - "basically" is verbal crutch -> TRUE filler
        # - "like Redis" is comparative preposition ("such as Redis") -> FALSE POSITIVE (filtered out)
        # - terminal "right?" is confirmation crutch -> TRUE filler
        text = "Um, basically we will use a cache, like Redis, right?"
        detected = tracker.process_utterance(text, rel_time_sec=10.0)
        
        words = [d["word"] for d in detected]
        self.assertIn("um", words)
        self.assertIn("basically", words)
        self.assertIn("right", words)
        self.assertNotIn("like", words)

        self.assertEqual(tracker.counts["um"], 1)
        self.assertEqual(tracker.counts["basically"], 1)
        self.assertEqual(tracker.counts["like"], 0)
        self.assertEqual(tracker.counts["right"], 1)
        self.assertEqual(tracker.total_fillers, 3)

    def test_false_positive_rejection(self):
        """Tests that legitimate English words identified in CRITIQUE.md are not flagged as fillers."""
        tracker = FillerWordTracker()
        
        # 1. "like a B-tree" and "looks like"
        text1 = "We will structure the index like a B-tree because it looks like the best fit."
        detected1 = tracker.process_utterance(text1)
        self.assertEqual(len(detected1), 0, f"False positives detected: {detected1}")
        self.assertEqual(tracker.counts["like"], 0)

        # 2. "the right shard" and "right now"
        text2 = "We need to route to the right shard right now."
        detected2 = tracker.process_utterance(text2)
        self.assertEqual(len(detected2), 0, f"False positives detected: {detected2}")
        self.assertEqual(tracker.counts["right"], 0)

        # 3. "scales well" and "works well"
        text3 = "This service scales well and works well under heavy load."
        detected3 = tracker.process_utterance(text3)
        self.assertEqual(len(detected3), 0, f"False positives detected: {detected3}")
        self.assertEqual(tracker.counts.get("well", 0), 0)

        # 4. "it actually fails over"
        text4 = "When the leader dies, it actually fails over to the follower."
        detected4 = tracker.process_utterance(text4)
        self.assertEqual(len(detected4), 0, f"False positives detected: {detected4}")
        self.assertEqual(tracker.counts["actually"], 0)

        self.assertEqual(tracker.total_fillers, 0)

    def test_true_positive_fillers(self):
        """Tests true filler words and verbal crutches."""
        tracker = FillerWordTracker()
        
        # 1. Leading "Well, " and hesitation "like, "
        text1 = "Well, I think it is, like, sort of complex."
        detected1 = tracker.process_utterance(text1)
        words1 = [d["word"] for d in detected1]
        self.assertIn("well", words1)
        self.assertIn("like", words1)
        self.assertIn("sort of", words1)

        # 2. Terminal affirmation "right?"
        text2 = "We will partition by user ID, right?"
        detected2 = tracker.process_utterance(text2)
        words2 = [d["word"] for d in detected2]
        self.assertIn("right", words2)

        # 3. Vocal disfluencies "uh" and "like uh"
        text3 = "We could, like uh, use Kafka."
        detected3 = tracker.process_utterance(text3)
        words3 = [d["word"] for d in detected3]
        self.assertIn("uh", words3)
        self.assertIn("like", words3)

    def test_detection_phrases(self):
        tracker = FillerWordTracker()
        text = "You know, it is kind of complex, but at the end of the day it works."
        detected = tracker.process_utterance(text, rel_time_sec=20.0)
        
        words = [d["word"] for d in detected]
        self.assertIn("you know", words)
        self.assertIn("kind of", words)
        self.assertIn("at the end of the day", words)
        self.assertEqual(tracker.counts["you know"], 1)
        self.assertEqual(tracker.counts["kind of"], 1)
        self.assertEqual(tracker.counts["at the end of the day"], 1)

    def test_speaking_time_normalization(self):
        """
        Tests that FPM is normalized against active speaking minutes rather than
        total elapsed wall-clock session time.
        """
        tracker = FillerWordTracker()
        # Simulate 12 seconds of active candidate speech with 2 fillers
        # 12 seconds = 0.2 minutes. 2 fillers / 0.2 min = 10.0 FPM
        tracker.process_utterance("Um, basically this is a system.", duration_sec=12.0)
        
        metrics = tracker.get_metrics()
        self.assertEqual(metrics["total_fillers"], 2)
        self.assertEqual(metrics["active_speaking_seconds"], 12.0)
        self.assertEqual(metrics["active_speaking_minutes"], 0.2)
        self.assertEqual(metrics["fillers_per_minute"], 10.0)
        self.assertTrue(metrics["clean_speech_percentage"] < 100.0)
        self.assertTrue(len(metrics["coaching_tips"]) > 0)

    def test_clean_speech_zero_fillers(self):
        tracker = FillerWordTracker()
        tracker.process_utterance("We use consistent hashing with virtual nodes.", duration_sec=30.0)
        metrics = tracker.get_metrics()
        self.assertEqual(metrics["total_fillers"], 0)
        self.assertEqual(metrics["fillers_per_minute"], 0.0)
        self.assertEqual(metrics["clean_speech_percentage"], 100.0)

if __name__ == "__main__":
    unittest.main()
