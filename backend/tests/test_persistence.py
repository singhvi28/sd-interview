import asyncio
import os
import tempfile
import unittest
from app.db.database import init_db, get_db_connection, checkpoint_wal, SCHEMA_VERSION
from app.db.models import SessionRecord, TurnRecord
from app.db.repository import SessionRepository
from app.session_actor import SessionActor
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
            await asyncio.wait_for(actor.inbox.join(), timeout=2.0)

            # Candidate speech
            await actor.inbox.put({
                "action": "candidate_speech",
                "text": "I will start by defining the functional requirements.",
                "is_final": True
            })
            await asyncio.wait_for(actor.inbox.join(), timeout=2.0)
            await asyncio.wait_for(actor.wait_current_turn(), timeout=2.0)

            # Verify turns in database
            turns = await actor.repo.get_turns("test_actor_persist_1")
            self.assertTrue(len(turns) >= 2)

            await actor.terminate()

        asyncio.run(run_test())

    def test_pragmas_indexes_snapshot_cap_and_cascade_delete(self):
        async def run_test():
            await init_db(self.db_path)
            repo = SessionRepository(self.db_path)

            # 1. Verify per-connection PRAGMAs and secondary indexes
            async with get_db_connection(self.db_path) as db:
                fk = (await (await db.execute("PRAGMA foreign_keys;")).fetchone())[0]
                sync = (await (await db.execute("PRAGMA synchronous;")).fetchone())[0]
                busy = (await (await db.execute("PRAGMA busy_timeout;")).fetchone())[0]
                u_ver = (await (await db.execute("PRAGMA user_version;")).fetchone())[0]
                idx_rows = await (await db.execute(
                    "SELECT name FROM sqlite_master WHERE type='index'"
                )).fetchall()
                idx_names = {r[0] for r in idx_rows}

            self.assertEqual(fk, 1)
            self.assertEqual(sync, 1)  # NORMAL
            self.assertEqual(busy, 10000)
            self.assertEqual(u_ver, SCHEMA_VERSION)
            for expected in (
                "idx_sessions_created_at",
                "idx_turns_session_id",
                "idx_code_snapshots_session_id",
                "idx_diagram_snapshots_session_id",
            ):
                self.assertIn(expected, idx_names)

            # 2. Verify diagram_snapshots deduplication and 3-row cap per session
            await repo.create_or_update_session(SessionRecord(
                id="sess_cap", track="hld", problem_id="rate_limiter", difficulty="senior"
            ))
            # Duplicate consecutive PNGs should not create extra rows
            id1 = await repo.save_diagram_snapshot("sess_cap", [], "v1", image_png=b"png_1")
            id1_dup = await repo.save_diagram_snapshot("sess_cap", [], "v1", image_png=b"png_1")
            self.assertEqual(id1, id1_dup)

            # Insert 5 distinct snapshots -> only latest 3 should be kept
            for i in range(2, 7):
                await repo.save_diagram_snapshot("sess_cap", [], f"v{i}", image_png=f"png_{i}".encode())

            async with get_db_connection(self.db_path) as db:
                snap_count = (await (await db.execute(
                    "SELECT count(*) FROM diagram_snapshots WHERE session_id = 'sess_cap'"
                )).fetchone())[0]
            self.assertEqual(snap_count, 3)

            # 3. Verify delete_session cascades via PRAGMA foreign_keys = ON
            await repo.add_turn(TurnRecord(session_id="sess_cap", role="candidate", text="hi", timestamp=1.0))
            await repo.save_evaluation("sess_cap", "# Report", {}, verdict="Hire")
            deleted = await repo.delete_session("sess_cap")
            self.assertTrue(deleted)

            self.assertIsNone(await repo.get_session("sess_cap"))
            self.assertEqual(await repo.get_turns("sess_cap"), [])
            self.assertIsNone(await repo.get_evaluation("sess_cap"))
            async with get_db_connection(self.db_path) as db:
                snap_after = (await (await db.execute(
                    "SELECT count(*) FROM diagram_snapshots WHERE session_id = 'sess_cap'"
                )).fetchone())[0]
            self.assertEqual(snap_after, 0)

            await checkpoint_wal(self.db_path)

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
