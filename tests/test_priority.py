import importlib.util
import json
from datetime import date, datetime
from html import unescape
from pathlib import Path
import re
import unittest
from unittest.mock import MagicMock, mock_open, patch
from urllib.parse import urljoin

import flask
import psycopg2.pool
import cryptography.fernet
import waitress


MODULE_PATH = Path(__file__).resolve().parents[1] / "jobs" / "WebTableViewer.py"


def load_app():
    pool = MagicMock()
    conn = pool.getconn.return_value
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (1,)
    config = {"host": "test", "database": "test", "user": "test", "encrypted_password": "test"}
    spec = importlib.util.spec_from_file_location("web_table_viewer_test", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    with patch("os.path.exists", return_value=True), \
         patch("builtins.open", mock_open(read_data=b"key")), \
         patch("json.load", return_value=config), \
         patch("cryptography.fernet.Fernet") as fernet, \
         patch("psycopg2.pool.ThreadedConnectionPool", return_value=pool):
        fernet.return_value.decrypt.return_value = b"password"
        spec.loader.exec_module(module)
    return module, conn, cursor


class PriorityPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module, cls.conn, cls.cursor = load_app()
        cls.client = cls.module.app.test_client()

    def setUp(self):
        self.conn.reset_mock()
        self.cursor.reset_mock()
        self.cursor.rowcount = 1

    def test_version_badge_on_both_pages(self):
        self.cursor.fetchall.return_value = []
        for url in ("/", "/priority"):
            with patch.object(self.module, "APP_VERSION", "9.8.7"):
                self.assertIn('<span class="version-badge">v9.8.7</span>', self.client.get(url).get_data(as_text=True))
            with patch.object(self.module, "APP_VERSION", ""):
                self.assertNotIn('version-badge', self.client.get(url).get_data(as_text=True))

    def test_version_is_read_from_checkout(self):
        expected = (MODULE_PATH.parents[1] / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(self.module.read_app_version(), expected)

    def test_priority_rows_and_multiline_notes(self):
        notes = 'First line\n<note> "quoted"'
        self.cursor.fetchall.return_value = [{"sid": 7, "job_no": "123", "priority": 0, "primary_contact": "Contact", "folder_name": "Folder A", "client_name": "Different client", "status": "cad", "notes": notes}]
        response = self.client.get("/priority")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertLess(html.index('data-sort-column="0">job_no'), html.index('data-sort-column="1">priority'))
        self.assertLess(html.index('data-sort-column="1">priority'), html.index('data-sort-column="2">Status'))
        self.assertLess(html.index('data-sort-column="2">Status'), html.index('data-sort-column="3">folder_name'))
        self.assertLess(html.index('data-sort-column="3">folder_name'), html.index('data-sort-column="4">primary_contact'))
        self.assertLess(html.index('<td>Folder A</td>'), html.index('<td>Contact</td>'))
        self.assertNotIn('Different client', html)
        self.assertIn('class="sortable sort-asc" scope="col" aria-sort="ascending"', html)
        self.assertIn('data-sort-column="5">Notes', html)
        self.assertIn('<textarea id="notes-text" rows="8" readonly></textarea>', html)
        self.assertIn('<textarea id="new-note" rows="5"></textarea>', html)
        self.assertIn('data-original="0"', html)
        self.assertIn('<option value="0" data-legacy selected>Current: 0</option>', html)
        self.assertIn('<td class="job-col"><a href="./?job=7">123</a></td>', html)
        self.assertIn('<td data-sort-value="cad"><span class="status-badge col-pink">CAD</span></td>', html)
        self.assertIn('class="filter-btn notes-button" aria-label="Notes for job 123: note age unknown"', html)
        self.assertIn('data-note-timestamp=""', html)
        self.assertEqual(json.loads(unescape(re.search(r'data-notes="([^"]*)"', html).group(1))), notes)
        query = self.cursor.execute.call_args.args[0]
        self.assertIn("priority", query)
        self.assertIn("primary_contact", query)
        self.assertIn("folder_name", query)
        self.assertIn("WHERE active IS TRUE", query)
        self.assertIn("WHEN priority BETWEEN 1 AND 20 THEN 0", query)
        self.assertIn("WHEN priority IS NULL THEN 2", query)

    def test_notes_indicator_ignores_empty_and_whitespace_notes(self):
        for notes in (None, '', '  \n  '):
            with self.subTest(notes=notes):
                self.cursor.fetchall.return_value = [{"sid": 7, "job_no": "123", "priority": None,
                                                       "status": None, "notes": notes}]
                html = self.client.get('/priority').get_data(as_text=True)
                self.assertIn('class="filter-btn notes-button" aria-label="Notes for job 123: no notes"', html)
                self.assertIn('data-note-timestamp=""', html)

    def test_note_timestamp_uses_latest_valid_app_timestamp(self):
        notes = ('[12/01/26 10:00 AM] Old\n\n[12/16/26 11:30 PM] New\n'
                 '[02/30/26 10:00 AM] Invalid\n[12/15/26 09:00 AM] Previous')
        expected = datetime(2026, 12, 16, 23, 30).timestamp()
        self.assertEqual(self.module.latest_note_timestamp(notes), expected)
        self.assertIsNone(self.module.latest_note_timestamp('Legacy note with no date'))
        self.assertIsNone(self.module.latest_note_timestamp('[02/30/26 10:00 AM] Bad date'))
        self.cursor.fetchall.return_value = [{"sid": 7, "job_no": "123", "priority": None,
                                               "status": None, "notes": notes}]
        html = self.client.get('/priority').get_data(as_text=True)
        self.assertIn(f'data-note-timestamp="{expected}"', html)

    def test_priority_link_respects_application_mount_path(self):
        self.cursor.fetchall.return_value = [{"sid": 7, "job_no": "123", "priority": 1,
                                               "client_name": "Client", "status": None, "notes": ""}]
        response = self.client.get("/priority")
        html = response.get_data(as_text=True)
        href = unescape(re.search(r'<td class="job-col"><a href="([^"]+)"', html).group(1))
        self.assertEqual(urljoin('http://192.168.1.102/jobs.dev/priority', href),
                         'http://192.168.1.102/jobs.dev/?job=7')
        self.assertEqual(urljoin('http://localhost/priority', href), 'http://localhost/?job=7')
        self.assertIn('id="priority-row-counter">Showing 1 of 1 active jobs', html)
        self.assertIn('<h2 id="priority-heading">Priority Jobs - All Active</h2>', html)

    def test_status_colors_match_tracker_and_empty_status(self):
        colors = {
            "schedule_chris": "col-green", "field_work": "col-green", "chris_2nd_visit": "col-green",
            "res_dept": "col-blue", "res_dept_2": "col-blue",
            "cad": "col-pink", "cad_changes": "col-pink",
            "review_by_nick": "col-orange", "nicholas_review_2": "col-orange",
            "invoicing": "col-yellow",
            "active": "", "drone": "", "wetlands": "", "back_to_cad_or_research": "",
            "prelim_to_client": "", "response_client": "", "remove_prelim": "", "finalize_plan": "",
            "close_case_gis": "", "three_copies": "", "file_w_registry": "", "unknown": ""
        }
        labels = {
            "active": "ACTIVE", "drone": "DRONE", "wetlands": "WETLANDS",
            "schedule_chris": "FIELDWORK SCHED", "res_dept": "RES DEPT",
            "field_work": "FIELD WORK", "cad": "CAD", "res_dept_2": "RES DEPT 2",
            "chris_2nd_visit": "FIELDWORK 2", "cad_changes": "CAD CHANGES",
            "review_by_nick": "REV NICK", "back_to_cad_or_research": "RES/CAD RETURN",
            "nicholas_review_2": "REVIEW BY NICK 2", "prelim_to_client": "CLIENT PRELIM",
            "response_client": "CLIENT RESPONSE", "remove_prelim": "REM PRELIM",
            "invoicing": "INVOICING", "finalize_plan": "FINALIZE PLAN",
            "close_case_gis": "CLOSE GIS", "three_copies": "3 COPIES",
            "file_w_registry": "FILE REGISTRY"
        }
        for status, color in colors.items():
            with self.subTest(status=status):
                self.cursor.fetchall.return_value = [{"sid": 7, "job_no": "123", "priority": None, "client_name": "Client", "status": status, "notes": ""}]
                html = self.client.get("/priority").get_data(as_text=True)
                self.assertIn(f'<td data-sort-value="{status}"><span class="status-badge {color}">{labels.get(status, status.upper())}</span></td>', html)
        self.cursor.fetchall.return_value = [{"sid": 7, "job_no": "123", "priority": None, "client_name": "Client", "status": None, "notes": ""}]
        html = self.client.get("/priority").get_data(as_text=True)
        self.assertIn('<td data-sort-value="">—</td>', html)

    def test_active_tracker_keeps_shared_workflow_columns(self):
        with self.module.app.test_request_context():
            row = {field: False for field in self.module.BOOLEAN_FIELDS}
            row.update(sid=1, job_no="123", priority=10, primary_contact="Contact", folder_name="Folder A", client_name="Different client", rev_no=None, owner=None, locus_addr=None, town=None,
                       start_date=date(2026, 1, 2), is_there_a_deadline=date(2026, 2, 3), date_file_closed=None, highlighted_col="cad")
            html = self.module.render_template("index.html", rows=[row], error=None, **self.module.get_env_context())
        self.assertIn('<a href="priority?job=1">123</a>', html)
        self.assertIn('data-original="2026-01-02"', html)
        self.assertIn('data-original="2026-02-03"', html)
        self.assertIn('id="last-sync" role="status" aria-live="polite"', html)
        self.assertIn('<span class="priority-select priority-badge" data-level="10">10</span>', html)
        self.assertLess(html.index('>Job No</th>'), html.index('>Priority</th>'))
        self.assertLess(html.index('>Priority</th>'), html.index('>Folder Name</th>'))
        self.assertLess(html.index('>Folder Name</th>'), html.index('>Primary Contact</th>'))
        self.assertLess(html.index('class="folder-col truncate-cell sticky-col-3">Folder A</td>'),
                        html.index('class="client-col truncate-cell">Contact</td>'))
        self.assertIn('data-search="123 Contact  Folder A ', html)
        self.assertNotIn('>Owner</th>', html)
        self.assertNotIn('owner-filter', html)
        self.assertNotIn('Different client', html)
        self.assertIn('folder_name', self.module.SQL_QUERY)
        self.assertIn('primary_contact', self.module.SQL_QUERY)
        self.assertIn('priority', self.module.SQL_QUERY)
        self.assertIn('WHEN priority BETWEEN 1 AND 20 THEN 0', self.module.SQL_QUERY)
        self.assertIn('WHEN priority IS NULL THEN 2', self.module.SQL_QUERY)
        self.assertIn('CASE WHEN priority BETWEEN 1 AND 20 THEN priority END ASC', self.module.SQL_QUERY)
        self.assertIn('class="sticky-col-2 sortable sort-asc" aria-sort="ascending"', html)
        self.assertIn('center check-cell col-pink highlighted', html)
        self.assertIn('data-col="cad"', html)
        self.assertIn('center check-cell col-green', html)
        self.assertEqual(html.count('class="center check-cell '), len(self.module.BOOLEAN_FIELDS))

    def test_tracker_link_and_unassigned_priority_under_mount_path(self):
        row = {field: False for field in self.module.BOOLEAN_FIELDS}
        row.update(sid=7, job_no="123", priority=None, primary_contact=None, rev_no=None, owner=None, locus_addr=None, town=None,
                   start_date=None, is_there_a_deadline=None, date_file_closed=None, highlighted_col=None)
        self.cursor.fetchall.return_value = [row]
        html = self.client.get("/").get_data(as_text=True)
        href = unescape(re.search(r'<td class="mono job-col sticky-col-1"><a href="([^"]+)"', html).group(1))
        self.assertEqual(urljoin('http://192.168.1.102/jobs.dev/', href),
                         'http://192.168.1.102/jobs.dev/priority?job=7')
        self.assertEqual(urljoin('http://localhost/', href), 'http://localhost/priority?job=7')
        self.assertIn('<span class="priority-select priority-badge" data-level=""></span>', html)
        self.assertIn('class="folder-col truncate-cell sticky-col-3"></td>', html)
        self.assertIn('class="client-col truncate-cell"></td>', html)

    def test_jobs_api_returns_primary_contact(self):
        self.cursor.fetchall.return_value = [{"primary_contact": "Contact", "folder_name": "Folder A"}]
        response = self.client.get('/api/jobs')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['rows'][0]['primary_contact'], 'Contact')
        self.assertEqual(response.get_json()['rows'][0]['folder_name'], 'Folder A')
        self.assertIn('primary_contact', self.cursor.execute.call_args.args[0])
        self.assertIn('folder_name', self.cursor.execute.call_args.args[0])

    def test_tracker_and_priority_share_selected_row_style(self):
        css = (MODULE_PATH.parent / "static" / "style.css").read_text(encoding="utf-8")
        self.assertRegex(css, r'tbody tr\.row-selected td\s*\{\s*'
                              r'box-shadow:\s*inset 0 2px 0 #facc15, inset 0 -2px 0 #facc15;\s*\}')
        self.assertIn('tbody tr.row-selected td:first-child', css)
        self.assertIn('tbody tr.row-selected td:last-child', css)
        self.assertNotIn('background-color: #51451b', css)
        self.assertIn('#jobs-table tbody tr.row-selected td.check-cell.highlighted', css)
        self.assertIn('inset 0 0 0 2px var(--highlight-border)', css)
        self.assertNotIn('tr.row-selected .notes-button', css)
        self.assertIn('.notes-button[data-recency="fresh"]::before', css)

    def test_priority_dropdown_values_and_selection(self):
        for priority in (None, 0, *range(1, 21), 21):
            with self.subTest(priority=priority):
                self.cursor.fetchall.return_value = [{"sid": 8, "job_no": "456", "priority": priority, "client_name": "Client", "status": "cad", "notes": ""}]
                html = self.client.get("/priority").get_data(as_text=True)
                self.assertIn('aria-label="Priority for job 456"', html)
                expected_level = priority if priority in range(1, 21) else ""
                self.assertIn(f'data-level="{expected_level}"', html)
                for level in range(1, 21):
                    self.assertRegex(html, rf'<option value="{level}"\s*{("selected" if level == priority else "")}>{level}</option>')
                self.assertIn('<option value="" selected>N/A</option>' if priority is None else '<option value="" >N/A</option>', html)

    def test_priority_deadline_is_last_column(self):
        for deadline in (None, datetime(2026, 12, 31).date()):
            with self.subTest(deadline=deadline):
                self.cursor.fetchall.return_value = [{
                    "sid": 8, "job_no": "456", "priority": None, "status": None,
                    "notes": "", "is_there_a_deadline": deadline
                }]
                html = self.client.get("/priority").get_data(as_text=True)
                self.assertIn('data-sort-column="6">Deadline</button></th>', html)
                expected = deadline.isoformat() if deadline else ""
                self.assertRegex(html, rf'<input type="date" data-field="is_there_a_deadline"\s+'
                                       rf'aria-label="Deadline for job 456"\s+data-original="{expected}"\s+value="{expected}">')
                self.assertLess(html.index('src="static/deadline.js"'), html.index('src="static/priority.js"'))
                self.assertIn("is_there_a_deadline", self.cursor.execute.call_args.args[0])

    def test_priority_color_ramp_has_twenty_distinct_ordered_hues(self):
        css = (MODULE_PATH.parent / "static" / "style.css").read_text(encoding="utf-8")
        colors = {int(level): int(hue) for level, hue in re.findall(
            r'\.priority-select\[data-level="(\d+)"\]\s*\{\s*--priority-hue:\s*(\d+);', css
        )}
        self.assertEqual(set(colors), set(range(1, 21)))
        hues = [colors[level] for level in range(1, 21)]
        self.assertEqual(hues[0], 0)
        self.assertEqual(hues[-1], 120)
        self.assertTrue(all(left < right for left, right in zip(hues, hues[1:])))

    def test_save_and_clear_deadline(self):
        for value in ("2026-12-31", ""):
            with self.subTest(value=value):
                response = self.client.post("/update", json={
                    "sid": "8", "field": "is_there_a_deadline", "value": value
                })
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.get_json()["success"])
                self.assertEqual(self.cursor.execute.call_args.args[1], (value or None, "8"))
        self.assertEqual(self.conn.commit.call_count, 2)

    def test_save_and_clear_priority(self):
        for value, original in ((3, None), (None, 5), (1, 0), (20, 21), (6, 20)):
            with self.subTest(value=value, original=original):
                response = self.client.post("/priority/update", json={"sid": 7, "value": value, "original": original})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.cursor.execute.call_args.args[1], (value, 7, original))
                self.assertIn("IS NOT DISTINCT FROM", self.cursor.execute.call_args.args[0])
        self.assertEqual(self.conn.commit.call_count, 5)

    def test_invalid_priority_and_conflicts(self):
        for value in (0, 21, True, "1", [], 1.0):
            with self.subTest(value=value):
                response = self.client.post("/priority/update", json={"sid": 7, "value": value, "original": None})
                self.assertEqual(response.status_code, 400)
        response = self.client.post("/priority/update", json={"sid": 7, "value": 1})
        self.assertEqual(response.status_code, 400)
        self.cursor.execute.assert_not_called()
        self.cursor.rowcount = 0
        response = self.client.post("/priority/update", json={"sid": 7, "value": 2, "original": None})
        self.assertEqual(response.status_code, 409)
        self.conn.rollback.assert_called_once()
        self.conn.commit.assert_not_called()

    def test_save_notes_and_preserve_newlines(self):
        notes = "  First line\nSecond line  "
        response = self.client.post("/update", json={"sid": 7, "field": "notes", "value": notes})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["success"])
        self.assertEqual(self.cursor.execute.call_args.args[1], (notes, 7))
        self.conn.commit.assert_called_once()

    def test_reject_invalid_notes_and_missing_job(self):
        response = self.client.post("/update", json={"sid": 7, "field": "notes", "value": ["not text"]})
        self.assertEqual(response.status_code, 400)
        self.cursor.execute.assert_not_called()
        self.cursor.rowcount = 0
        response = self.client.post("/update", json={"sid": 999, "field": "notes", "value": "test"})
        self.assertEqual(response.status_code, 404)
        self.conn.rollback.assert_called_once()
        self.conn.commit.assert_not_called()

    def test_new_note_gets_timestamp_and_preserves_existing_text(self):
        with patch.object(self.module, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 16, 10, 22)
            response = self.client.post("/notes", json={
                "sid": 7, "original": "Old note", "existing": "Old note",
                "new_note": "First line\nSecond line"
            })
        expected = "[12/16/26 10:22 AM] First line\nSecond line\n\nOld note"
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["notes"], expected)
        self.assertEqual(response.get_json()["note_timestamp"], datetime(2026, 12, 16, 10, 22).timestamp())
        self.assertEqual(response.get_json()["server_time"], datetime(2026, 12, 16, 10, 22).timestamp())
        self.assertEqual(self.cursor.execute.call_args.args[1], (expected, 7, "Old note"))
        self.assertIn("COALESCE(notes, '') = %s", self.cursor.execute.call_args.args[0])
        self.conn.commit.assert_called_once()

    def test_multiple_new_notes_are_newest_first(self):
        with patch.object(self.module, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 16, 10, 0)
            response = self.client.post("/notes", json={"sid": 7, "original": "Legacy", "existing": "Legacy", "new_note": "First"})
            previous = response.get_json()["notes"]
            clock.now.return_value = datetime(2026, 12, 16, 11, 0)
            response = self.client.post("/notes", json={"sid": 7, "original": previous, "existing": previous, "new_note": "Second"})
        self.assertEqual(response.get_json()["notes"], "[12/16/26 11:00 AM] Second\n\n[12/16/26 10:00 AM] First\n\nLegacy")
        self.assertEqual(self.cursor.execute.call_args.args[1][2], previous)

    def test_first_note_and_edit_only(self):
        with patch.object(self.module, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 16, 15, 5)
            response = self.client.post("/notes", json={"sid": 7, "original": "", "existing": "", "new_note": "New"})
            self.assertEqual(response.get_json()["notes"], "[12/16/26 03:05 PM] New")
            response = self.client.post("/notes", json={"sid": 7, "original": "Old", "existing": "Edited", "new_note": "  "})
            self.assertEqual(response.get_json()["notes"], "Edited")
            self.assertEqual(clock.now.call_count, 3)

    def test_notes_conflict_and_invalid_input(self):
        response = self.client.post("/notes", json={"sid": 7, "original": "", "existing": "", "new_note": None})
        self.assertEqual(response.status_code, 400)
        self.cursor.execute.assert_not_called()
        self.cursor.rowcount = 0
        response = self.client.post("/notes", json={"sid": 7, "original": "old", "existing": "old", "new_note": "new"})
        self.assertEqual(response.status_code, 409)
        self.conn.rollback.assert_called_once()
        self.conn.commit.assert_not_called()

    def test_query_errors_are_visible(self):
        self.cursor.execute.side_effect = Exception("database unavailable")
        try:
            response = self.client.get("/priority")
            self.assertIn("database unavailable", response.get_data(as_text=True))
            self.conn.rollback.assert_called_once()
        finally:
            self.cursor.execute.side_effect = None


if __name__ == "__main__":
    unittest.main()
