import asyncio
import os
import tempfile
import unittest
from app.db.database import init_db
from app.db.models import SessionRecord, TurnRecord
from app.db.repository import SessionRepository
from app.session_actor import SessionActor, ActorState
from app.providers.fake_provider import FakeProvider


class TestPersistence(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_sd.db")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_repository_crud(self):
        async def run_test():
            await init_db(self.db_path)
            repo = SessionRepository(self.db_path)

            # Create session
            session = SessionRecord(
                id="test_sess_persist_1",
                track="hld",
                problem_id="rate_limiter",
                difficulty="senior"
            )
            await repo.create_or_update_session(session)

            fetched = await repo.get_session("test_sess_persist_1")
            self.assertIsNotNone(fetched)
            self.assertEqual(fetched.problem_id, "rate_limiter")
            self.assertEqual(fetched.status, "active")

            # Add turns
            t1 = TurnRecord(
                session_id="test_sess_persist_1",
                role="candidate",
                text="Should this handle 1M QPS?",
                timestamp=5.2
            )
            t2 = TurnRecord(
                session_id="test_sess_persist_1",
                role="interviewer",
                text="Yes, design for 1M QPS with multi-region replication.",
                timestamp=10.4
            )
            await repo.add_turn(t1)
            await repo.add_turn(t2)

            turns = await repo.get_turns("test_sess_persist_1")
            self.assertEqual(len(turns), 2)
            self.assertEqual(turns[0].role, "candidate")
            self.assertEqual(turns[1].role, "interviewer")

            # Snapshots
            await repo.save_code_snapshot(
                "test_sess_persist_1",
                {"solution.py": "def rate_limit(): pass"}
            )
            await repo.save_diagram_snapshot(
                "test_sess_persist_1",
                elements=[{"id": "node1", "label": "Gateway"}],
                summary="Client -> Gateway"
            )

            # Save evaluation
            await repo.save_evaluation(
                session_id="test_sess_persist_1",
                report_markdown="# Strong Hire Report",
                metrics={"fpm": 1.2, "total_fillers": 2},
                verdict="Strong Hire",
                score=4.8
            )

            eval_record = await repo.get_evaluation("test_sess_persist_1")
            self.assertIsNotNone(eval_record)
            self.assertEqual(eval_record["verdict"], "Strong Hire")
            self.assertEqual(eval_record["metrics"]["total_fillers"], 2)

            # Verify session status updated to completed
            updated_session = await repo.get_session("test_sess_persist_1")
            self.assertEqual(updated_session.status, "completed")

        asyncio.run(run_test())

    def test_actor_automatic_persistence(self):
        async def run_test():
            await init_db(self.db_path)
            fake_llm = FakeProvider(responses=["Welcome to your interview!", "Great design approach!"])

            actor = SessionActor(
                session_id="test_actor_persist_1",
                track="hld",
                problem_id="rate_limiter",
                llm_provider=fake_llm
            )
            actor.repo = SessionRepository(self.db_path)
            actor.start()

            # Start interview
            await actor.inbox.put({"action": "start"})
            await asyncio.sleep(0.05)

            # Candidate speech
            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "I will start by defining the functional requirements.",
                "is_final": True
            })
            await asyncio.sleep(0.05)

            # Verify turns in database
            turns = await actor.repo.get_turns("test_actor_persist_1")
            self.assertTrue(len(turns) >= 2)

            await actor.terminate()

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
