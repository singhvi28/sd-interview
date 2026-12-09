import unittest
from app.sentence_chunker import SentenceChunker


class TestSentenceChunker(unittest.TestCase):
    def test_incremental_sentence_emission(self):
        chunker = SentenceChunker(min_sentence_length=10)

        # Stream words one by one
        tokens = [
            "Hello ", "candidate, ", "welcome ", "to ", "the ", "interview. ",
            "Today ", "we ", "will ", "design ", "a ", "distributed ", "cache! ",
            "Are ", "you ", "ready?"
        ]

        sentences = []
        for token in tokens:
            emitted = chunker.add_delta(token)
            sentences.extend(emitted)

        flushed = chunker.flush()
        if flushed:
            sentences.append(flushed)

        self.assertEqual(len(sentences), 3)
        self.assertEqual(sentences[0], "Hello candidate, welcome to the interview.")
        self.assertEqual(sentences[1], "Today we will design a distributed cache!")
        self.assertEqual(sentences[2], "Are you ready?")

    def test_abbreviation_tolerance(self):
        chunker = SentenceChunker(min_sentence_length=10)
        # "e.g." should not trigger premature split
        tokens = ["We ", "can ", "use ", "in-memory ", "caches, ", "e.g. ", "Redis ", "or ", "Memcached. ", "Next ", "question."]

        sentences = []
        for token in tokens:
            sentences.extend(chunker.add_delta(token))
        flushed = chunker.flush()
        if flushed:
            sentences.append(flushed)

        self.assertEqual(len(sentences), 2)
        self.assertEqual(sentences[0], "We can use in-memory caches, e.g. Redis or Memcached.")
        self.assertEqual(sentences[1], "Next question.")

    def test_flush_without_punctuation(self):
        chunker = SentenceChunker(min_sentence_length=10)
        chunker.add_delta("This utterance has no punctuation")
        self.assertEqual(len(chunker.emitted_sentences), 0)

        flushed = chunker.flush()
        self.assertEqual(flushed, "This utterance has no punctuation")
        self.assertEqual(len(chunker.emitted_sentences), 1)


if __name__ == "__main__":
    unittest.main()
