import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import Promise, SourceRevision, WorkspaceSession
from pilot import snapshot_database


class SourceHistoryTest(TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "source.db"
        self.client = self.enterContext(TestClient(create_app(self.path)))
        self.user = self.client.post("/api/users", json={
            "name": "Priya", "email": "priya@example.com",
        }).raise_for_status().json()["id"]
        meeting = self.client.post("/api/meetings", json={
            "title": "Source checks", "date": "2026-12-15", "owner_id": self.user,
        }).raise_for_status().json()["id"]
        self.base = f"/api/meetings/{meeting}"

    def save(self, content):
        current = self.client.get(self.base + "/transcript").raise_for_status().json()
        return self.client.put(self.base + "/transcript", json={
            "text": content, "expected_updated_at": current["updated_at"],
        }).raise_for_status().json()

    def approve(self, source="manual", line=0, task="Send launch checklist", deadline="Friday"):
        url = self.base + "/commitments/" + source
        review = self.client.post(url, params={"manual_review": True}).raise_for_status().json()
        result = self.client.put(url, json={"revision": review["revision"], "approved": {str(line): {
            "task": task, "owner": "Priya", "deadline": deadline,
        }}}).raise_for_status().json()
        self.assertEqual(len(result["confirmed"]), 1)
        rows = self.client.get("/api/promises").raise_for_status().json()["items"]
        return next(item for item in rows if item["meeting_id"] == int(self.base.rsplit("/", 1)[1]) and item["source"] == source and item["line"] == line)

    def test_stale_manual_draft_cannot_overwrite_newer_text(self):
        original = self.save("Priya: Original notes.")
        latest = self.save("Priya: Newer notes.")
        conflict = self.client.put(self.base + "/transcript", json={
            "text": "Priya: Older draft.", "expected_updated_at": original["updated_at"],
        })
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(self.client.get(self.base + "/transcript").json()["text"], latest["text"])
        self.assertEqual(self.client.put(self.base + "/transcript", json={"text": "Unversioned overwrite"}).status_code, 409)
        saved = self.client.put(self.base + "/transcript", json={
            "text": "Priya: Compared draft.", "expected_updated_at": latest["updated_at"],
        }).raise_for_status().json()
        self.assertEqual(saved["text"], "Priya: Compared draft.")

    def test_changed_source_retains_history_and_pauses_follow_through(self):
        self.save("Priya: I'll send the launch checklist by Friday.")
        promise = self.approve()
        identifier = promise["id"]
        evidence_url = f"/api/promises/{identifier}/source-evidence"
        original = self.client.get(evidence_url).raise_for_status().json()
        self.assertTrue(original["available"])
        self.client.put(f"/api/promises/{identifier}/lifecycle", json={
            "actor_id": self.user, "version": 0, "status": "pending",
            "due_date": (date.today() - timedelta(days=1)).isoformat(), "prerequisites": [],
        }).raise_for_status()
        self.client.put(f"/api/profiles/{self.user}/notification-preferences", json={
            "enabled": True, "daily_summary": False,
        }).raise_for_status()
        self.save("Priya: That promise was a transcription error.")
        changed = self.client.get("/api/promises").json()["items"][0]
        self.assertTrue(changed["source_changed"])
        self.assertEqual(changed["source_revision"], promise["source_revision"])
        evidence = self.client.get(evidence_url).raise_for_status().json()
        self.assertEqual(evidence["quote"], original["quote"])
        self.assertEqual(evidence["recorded_at"], original["recorded_at"])
        self.assertEqual(self.client.post("/api/memory/search", json={
            "query": "launch checklist", "promises_only": True,
        }).raise_for_status().json()["matches"], [])
        self.assertEqual(self.client.get(f"/api/promises/{identifier}/follow-up").status_code, 409)
        completion = self.client.put(f"/api/promises/{identifier}/lifecycle", json={
            "actor_id": self.user, "version": 1, "status": "completed", "due_date": None,
            "prerequisites": [], "confirm_completion": True, "evidence": "Receipt reviewed.",
        })
        self.assertEqual(completion.status_code, 409)
        self.assertEqual(self.client.post(f"/api/profiles/{self.user}/notifications/check").json()["created"], 0)
        with TestClient(create_app(self.path)) as restarted:
            self.assertTrue(restarted.get(evidence_url).json()["source_changed"])
            self.assertEqual(restarted.get(evidence_url).json()["quote"], original["quote"])

    def test_reapproval_updates_revision_without_duplicate_promise(self):
        quote = "Priya: I'll send the launch checklist by Friday."
        self.save(quote)
        original = self.approve()
        self.save("Priya: The launch is confirmed.\n" + quote)
        self.assertTrue(self.client.get("/api/promises").json()["items"][0]["source_changed"])
        renewed = self.approve(line=1)
        self.assertEqual(renewed["id"], original["id"])
        self.assertNotEqual(renewed["source_revision"], original["source_revision"])
        self.assertFalse(renewed["source_changed"])
        self.assertEqual(self.client.get("/api/promises").json()["total"], 1)
        with Session(self.client.app.state.engine) as db:
            old = db.get(SourceRevision, (renewed["meeting_id"], "manual", original["source_revision"]))
            self.assertEqual(old.items[0]["quote"], "I'll send the launch checklist by Friday.")

    def test_audio_speaker_correction_retains_approved_speaker(self):
        segment = {"text": "I'll send the launch checklist by Friday.", "speaker": "SPEAKER_00", "start": 3., "end": 8.}
        with patch("app.audio.transcribe", return_value=[segment]):
            audio = self.client.post(self.base + "/audio-transcript", files={
                "file": ("meeting.wav", b"sample", "audio/wav"),
            }).raise_for_status().json()
        original = self.approve(source="audio")
        self.client.put(self.base + "/audio-transcript", json={
            "version": audio["version"], "texts": [segment["text"]], "names": {"SPEAKER_00": "Rahul"},
        }).raise_for_status()
        evidence = self.client.get(f"/api/promises/{original['id']}/source-evidence").raise_for_status().json()
        self.assertTrue(evidence["source_changed"])
        self.assertEqual(evidence["speaker"], "SPEAKER_00")
        self.assertEqual(evidence["start"], 3.)

    def test_changed_review_details_require_fresh_dates_and_completion_evidence(self):
        quote = "Priya: I'll send the launch checklist by Friday."
        self.save(quote)
        original = self.approve(deadline="Monday")
        self.client.put(f"/api/promises/{original['id']}/lifecycle", json={
            "actor_id": self.user, "version": 0, "status": "completed",
            "due_date": date.today().isoformat(), "prerequisites": [],
            "confirm_completion": True, "evidence": "Delivery receipt for the original task.",
        }).raise_for_status()
        follow_meeting = self.client.post("/api/meetings", json={
            "title": "Dependent work", "date": "2026-12-15", "owner_id": self.user,
        }).raise_for_status().json()["id"]
        follow_base = f"/api/meetings/{follow_meeting}"
        self.client.put(follow_base + "/transcript", json={
            "text": "Priya: I'll publish review notes by Friday.",
        }).raise_for_status()
        follow_review = self.client.post(follow_base + "/commitments/manual?manual_review=true").raise_for_status().json()
        self.client.put(follow_base + "/commitments/manual", json={
            "revision": follow_review["revision"], "approved": {"0": {"task": "Publish review notes", "owner": "Priya"}},
        }).raise_for_status()
        follow = next(item for item in self.client.get("/api/promises").json()["items"] if item["meeting_id"] == follow_meeting)
        self.client.put(f"/api/promises/{follow['id']}/lifecycle", json={
            "actor_id": self.user, "version": 0, "status": "completed", "due_date": None,
            "prerequisites": [original["id"]], "confirm_completion": True, "evidence": "Review notes delivered.",
        }).raise_for_status()
        self.save("Priya: Check the corrected task and deadline.\n" + quote)
        revised = self.approve(line=1, task="Send launch checklist to finance")
        self.assertIsNone(revised["due_date"])
        self.assertEqual(revised["workflow_status"], "unverified")
        self.assertGreater(revised["lifecycle_version"], 1)
        dependent = self.client.get(f"/api/promises/{follow['id']}/lifecycle").raise_for_status().json()["promise"]
        self.assertEqual(dependent["workflow_status"], "unverified")
        self.assertEqual(self.client.put(f"/api/promises/{original['id']}/lifecycle", json={
            "actor_id": self.user, "version": 1, "status": "pending", "due_date": None, "prerequisites": [],
        }).status_code, 409)

    def test_legacy_evidence_is_marked_when_no_matching_source_remains(self):
        self.save("Priya: I'll send the launch checklist by Friday.")
        promise = self.approve()
        self.save("Priya: The checklist request was withdrawn.")
        with Session(self.client.app.state.engine) as db:
            row = db.get(Promise, promise["id"])
            row.source_revision = None
            row.source_changed = False
            db.commit()
        with TestClient(create_app(self.path)) as restarted:
            item = restarted.get("/api/promises").json()["items"][0]
            self.assertTrue(item["source_changed"])
            self.assertIsNone(item["source_revision"])

    def test_readiness_reports_model_outage_and_database_availability(self):
        with patch("app.routes.httpx.Client", side_effect=httpx.ConnectError("offline")):
            result = self.client.get("/api/readiness").raise_for_status().json()
        self.assertEqual(result["database"], "available")
        self.assertEqual(result["extraction"], "unavailable")

    def test_both_backup_entry_points_remove_copied_sessions(self):
        with Session(self.client.app.state.engine) as db:
            db.add(WorkspaceSession(digest="x" * 64, expires_at=9999999999))
            db.commit()
        copy = self.path.with_name("backup.db")
        snapshot_database(self.path, copy)
        with closing(sqlite3.connect(copy)) as snapshot:
            self.assertEqual(snapshot.execute("SELECT COUNT(*) FROM workspace_sessions").fetchone()[0], 0)
            self.assertEqual(snapshot.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        with self.assertRaises(FileExistsError):
            snapshot_database(self.path, copy)
