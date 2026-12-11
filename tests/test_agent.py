"""Unit tests for the agent command parser and executor.

Run from the project root with:
    python3 -m unittest discover -s tests -v
"""

import unittest
from datetime import date

from job_tracker.agent import JobAgent, parse_command
from job_tracker.db import JobTrackerDB

TODAY = date(2026, 12, 11)  # fixed date so "tomorrow" is predictable


class TestParseCommand(unittest.TestCase):
    def test_applied_with_role(self):
        result = parse_command(
            "applied to Acme Corp for Test Automation Engineer", today=TODAY)
        self.assertEqual(result["intent"], "applied")
        self.assertEqual(result["company"], "Acme Corp")
        self.assertEqual(result["role"], "Test Automation Engineer")

    def test_applied_without_role(self):
        result = parse_command("applied to Globex", today=TODAY)
        self.assertEqual(result["intent"], "applied")
        self.assertEqual(result["company"], "Globex")
        self.assertEqual(result["role"], "")

    def test_save(self):
        result = parse_command("save Initech for SDET", today=TODAY)
        self.assertEqual(result["intent"], "save")
        self.assertEqual(result["company"], "Initech")
        self.assertEqual(result["role"], "SDET")

    def test_recruiter_called(self):
        result = parse_command(
            "recruiter Sarah from Acme Corp called about an interview",
            today=TODAY)
        self.assertEqual(result["intent"], "log_call")
        self.assertEqual(result["caller"], "Sarah")
        self.assertEqual(result["company"], "Acme Corp")
        self.assertEqual(result["notes"], "an interview")

    def test_person_called_without_recruiter_word(self):
        result = parse_command(
            "Sarah from Acme Corp called about the next steps", today=TODAY)
        self.assertEqual(result["intent"], "log_call")
        self.assertEqual(result["caller"], "Sarah")
        self.assertEqual(result["company"], "Acme Corp")

    def test_company_called_no_caller(self):
        result = parse_command("Globex called about an interview", today=TODAY)
        self.assertEqual(result["intent"], "log_call")
        self.assertEqual(result["caller"], "")
        self.assertEqual(result["company"], "Globex")

    def test_follow_up_tomorrow(self):
        result = parse_command("follow up with Acme Corp tomorrow", today=TODAY)
        self.assertEqual(result["intent"], "follow_up")
        self.assertEqual(result["company"], "Acme Corp")
        self.assertEqual(result["due_date"], "2026-12-12")

    def test_follow_up_in_days(self):
        result = parse_command("follow up with Globex in 3 days", today=TODAY)
        self.assertEqual(result["due_date"], "2026-12-14")

    def test_follow_up_explicit_date(self):
        result = parse_command("follow up with Globex on 2026-12-20",
                               today=TODAY)
        self.assertEqual(result["due_date"], "2026-12-20")

    def test_move_to_interview(self):
        result = parse_command("move Acme Corp to interview", today=TODAY)
        self.assertEqual(result["intent"], "set_status")
        self.assertEqual(result["status"], "Interview")

    def test_offer_and_rejection(self):
        self.assertEqual(
            parse_command("offer from Acme Corp", today=TODAY)["status"],
            "Offer")
        self.assertEqual(
            parse_command("rejected by Globex", today=TODAY)["status"],
            "Rejected")

    def test_unknown_command(self):
        result = parse_command("what is the weather like", today=TODAY)
        self.assertEqual(result["intent"], "unknown")

    def test_empty_command(self):
        self.assertEqual(parse_command("", today=TODAY)["intent"], "unknown")


class TestJobAgent(unittest.TestCase):
    def setUp(self):
        self.db = JobTrackerDB(":memory:")
        self.agent = JobAgent(self.db)

    def tearDown(self):
        self.db.close()

    def test_applied_creates_application(self):
        result = self.agent.handle(
            "applied to Acme Corp for Test Automation Engineer", today=TODAY)
        self.assertTrue(result["ok"])
        apps = self.db.list_applications()
        self.assertEqual(len(apps), 1)
        self.assertEqual(apps[0]["status"], "Applied")
        self.assertEqual(apps[0]["role"], "Test Automation Engineer")

    def test_applied_twice_updates_instead_of_duplicating(self):
        self.agent.handle("save Acme Corp for QA Engineer", today=TODAY)
        self.agent.handle("applied to Acme Corp", today=TODAY)
        apps = self.db.list_applications()
        self.assertEqual(len(apps), 1)
        self.assertEqual(apps[0]["status"], "Applied")

    def test_call_is_logged_and_moves_application_to_in_process(self):
        self.agent.handle("applied to Acme Corp for QA Engineer", today=TODAY)
        result = self.agent.handle(
            "recruiter Sarah from Acme Corp called about an interview",
            today=TODAY)
        self.assertTrue(result["ok"])
        calls = self.db.list_calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["caller"], "Sarah")
        self.assertEqual(self.db.list_applications()[0]["status"], "In Process")

    def test_follow_up_is_created(self):
        result = self.agent.handle("follow up with Acme Corp tomorrow",
                                   today=TODAY)
        self.assertTrue(result["ok"])
        follow_ups = self.db.list_follow_ups()
        self.assertEqual(len(follow_ups), 1)
        self.assertEqual(follow_ups[0]["due_date"], "2026-12-12")

    def test_unknown_command_fails_gracefully(self):
        result = self.agent.handle("make me a sandwich", today=TODAY)
        self.assertFalse(result["ok"])
        self.assertIn("didn't understand", result["message"])


if __name__ == "__main__":
    unittest.main()
