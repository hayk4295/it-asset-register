import io
import json
import sqlite3
import unittest
from contextlib import redirect_stderr, redirect_stdout

import asset_register as app

class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        app.setup(self.db)

    def test_assignment_and_return_preserve_audit(self):
        app.add(self.db, " it-001 ", "ThinkPad", "ABC123")
        app.transition(self.db, "it-001", "assign", "IT Support")
        self.assertEqual(app.list_assets(self.db, "assigned")[0]["custodian"], "IT Support")
        app.transition(self.db, "it-001", "check-in")
        app.transition(self.db, "it-001", "retire")
        self.assertEqual(app.list_assets(self.db)[0]["lifecycle"], "retired")
        self.assertEqual([(r["event"], r["custodian"]) for r in app.history(self.db, "it-001")],
                         [("registered", None), ("assigned", "IT Support"), ("checked_in", "IT Support"), ("retired", None)])

    def test_duplicate_and_failed_transitions_leave_no_extra_events(self):
        app.add(self.db, "A1", "Printer", "s1")
        with self.assertRaisesRegex(ValueError, "already"):
            app.add(self.db, "A2", "Other printer", "S1")
        app.transition(self.db, "A1", "assign", "Service Desk")
        with self.assertRaisesRegex(ValueError, "needs an available"):
            app.transition(self.db, "A1", "retire")
        self.assertEqual(len(app.list_assets(self.db)), 1)
        self.assertEqual(len(app.history(self.db, "A1")), 2)

    def test_empty_serial_does_not_block_second_asset(self):
        app.add(self.db, "A1", "Router")
        app.add(self.db, "A2", "Access point")
        self.assertEqual([row["tag"] for row in app.list_assets(self.db)], ["A1", "A2"])

    def test_cli_lists_empty_and_reports_bad_input(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(app.main(["--db", ":memory:", "list"]), 0)
            self.assertEqual(app.main(["--db", ":memory:", "add", "A 1", "Router"]), 2)
        self.assertEqual(json.loads(out.getvalue()), [])
        self.assertIn("asset tag", err.getvalue())

if __name__ == "__main__":
    unittest.main()
