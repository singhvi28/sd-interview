import unittest
from app.filler_tracker import FillerWordTracker

class TestFillerWordTracker(unittest.TestCase):
    def test_detection_single_words(self):
        tracker = FillerWordTracker()
        text = "Um, basically we will use a cache, like Redis, right?"
        detected = tracker.process_utterance(text, rel_time_sec=10.0)
        
        words = [d["word"] for d in detected]
        self.assertIn("um", words)
        self.assertIn("basically", words)
        self.assertIn("like", words)
        self.assertIn("right", words)
        self.assertEqual(tracker.counts["um"], 1)
        self.assertEqual(tracker.counts["basically"], 1)
        self.assertEqual(tracker.counts["like"], 1)
        self.assertEqual(tracker.counts["right"], 1)
        self.assertEqual(tracker.total_fillers, 4)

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

    def test_metrics_calculation(self):
        tracker = FillerWordTracker()
        tracker.process_utterance("Um, basically this is a system.", rel_time_sec=5.0)
        metrics = tracker.get_metrics()
        self.assertEqual(metrics["total_fillers"], 2)
        self.assertTrue(metrics["clean_speech_percentage"] < 100.0)
        self.assertTrue(len(metrics["coaching_tips"]) > 0)

if __name__ == "__main__":
    unittest.main()
