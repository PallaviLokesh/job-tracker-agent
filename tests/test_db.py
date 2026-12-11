"""Unit tests for the SQLite database layer (in-memory database)."""

import unittest
from datetime import date, timedelta

from job_tracker.db import JobTrackerDB


class TestJobTrackerDB(unittest.TestCase):
    def setUp(self):
        self.db = JobTrackerDB(":memory:")

    def tearDown(self):
        self.db.close()

    def test_create_and_list_application(self):
        app = self.db.create_application(
            "Acme Corp", role="Test Automation Engineer", status="Applied")
        self.assertEqual(app["company"], "Acme Corp")
        self.assertEqual(app["status"], "Applied")
        self.assertEqual(len(self.db.list_applications()), 1)

    def test_create_application_requires_company(self):
        with self.assertRaises(ValueError):
            self.db.create_application("  ")

    def test_create_application_rejects_bad_status(self):
        with self.assertRaises(ValueError):
            self.db.create_application("Acme Corp", status="Banana")

    def test_update_status(self):
        app = self.db.create_application("Acme Corp")
        updated = self.db.update_application_status(app["id"], "Interview")
        self.assertEqual(updated["status"], "Interview")

    def test_update_missing_application_returns_none(self):
        self.assertIsNone(self.db.update_application_status(9999, "Offer"))

    def test_find_by_company_is_case_insensitive(self):
        self.db.create_application("Acme Corp")
        found = self.db.find_application_by_company("acme corp")
        self.assertIsNotNone(found)
        self.assertEqual(found["company"], "Acme Corp")

    def test_delete_application(self):
        app = self.db.create_application("Acme Corp")
        self.assertTrue(self.db.delete_application(app["id"]))
        self.assertEqual(self.db.list_applications(), [])
        self.assertFalse(self.db.delete_application(app["id"]))

    def test_log_call_links_to_application(self):
        app = self.db.create_application("Acme Corp", status="Applied")
        call = self.db.log_call("Acme Corp", caller="Sarah",
                                notes="screening call")
        self.assertEqual(call["application_id"], app["id"])
        self.assertEqual(len(self.db.list_calls()), 1)

    def test_follow_up_due_logic(self):
        today = date.today()
        self.db.create_follow_up("Acme Corp", due_date=today.isoformat())
        self.db.create_follow_up(
            "Globex", due_date=(today + timedelta(days=5)).isoformat())
        due = self.db.follow_ups_due()
        self.assertEqual([f["company"] for f in due], ["Acme Corp"])

    def test_complete_follow_up(self):
        fu = self.db.create_follow_up("Acme Corp")
        self.assertTrue(self.db.complete_follow_up(fu["id"]))
        self.assertEqual(self.db.list_follow_ups(), [])
        self.assertEqual(len(self.db.list_follow_ups(include_done=True)), 1)

    def test_follow_up_rejects_bad_date(self):
        with self.assertRaises(ValueError):
            self.db.create_follow_up("Acme Corp", due_date="next Friday-ish")

    def test_get_all_data_shape(self):
        self.db.create_application("Acme Corp", status="Applied")
        data = self.db.get_all_data()
        self.assertIn("Saved", data["statuses"])
        self.assertEqual(len(data["applications"]), 1)
        self.assertEqual(data["calls"], [])


if __name__ == "__main__":
    unittest.main()
