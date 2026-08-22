import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import envaudit


def write(directory, name, text):
    path = Path(directory) / name
    path.write_text(text, encoding="utf-8")
    return path


class ParseEnvTest(unittest.TestCase):
    def test_plain_pairs(self):
        values = envaudit.parse_env("A=1\nB=two\n")
        self.assertEqual(values, {"A": "1", "B": "two"})

    def test_export_and_quotes(self):
        values = envaudit.parse_env("export A='one two'\nB=\"three\"\n")
        self.assertEqual(values["A"], "one two")
        self.assertEqual(values["B"], "three")

    def test_comments(self):
        values = envaudit.parse_env("# note\nA=1 # trailing\nB=\"x # kept\"\n")
        self.assertEqual(values["A"], "1")
        self.assertEqual(values["B"], "x # kept")

    def test_missing_equals(self):
        with self.assertRaises(envaudit.EnvFormatError):
            envaudit.parse_env("A=1\nBROKEN\n")

    def test_empty_key(self):
        with self.assertRaises(envaudit.EnvFormatError):
            envaudit.parse_env("=1\n")


class AuditTest(unittest.TestCase):
    def test_clean(self):
        report = envaudit.audit({"A": "1"}, ["A"])
        self.assertTrue(report.ok)

    def test_missing_and_empty(self):
        report = envaudit.audit({"B": ""}, ["A", "B"])
        self.assertEqual([issue.code for issue in report.issues], ["missing", "empty"])

    def test_extra(self):
        report = envaudit.audit({"A": "1", "Z": "2"}, ["A"])
        self.assertEqual([issue.key for issue in report.issues], ["Z"])

    def test_ignore_extra(self):
        report = envaudit.audit({"A": "1", "Z": "2"}, ["A"], ignore_extra=True)
        self.assertTrue(report.ok)

    def test_allow_empty(self):
        report = envaudit.audit({"A": ""}, ["A"], allow_empty=True)
        self.assertTrue(report.ok)


class RunTest(unittest.TestCase):
    def test_run_reports_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = write(tmp, ".env", "A=1\n")
            schema = write(tmp, ".env.example", "A=\nB=\n")
            report = envaudit.run(env, schema)
        self.assertFalse(report.ok)
        self.assertEqual(report.issues[0].code, "missing")

    def test_main_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = write(tmp, ".env", "A=1\n")
            schema = write(tmp, ".env.example", "A=\n")
            self.assertEqual(envaudit.main([str(env), str(schema)]), 0)
            schema = write(tmp, ".env.example", "A=\nB=\n")
            self.assertEqual(envaudit.main([str(env), str(schema)]), 1)

    def test_main_bad_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = write(tmp, ".env", "BROKEN\n")
            schema = write(tmp, ".env.example", "A=\n")
            self.assertEqual(envaudit.main([str(env), str(schema)]), 2)

    def test_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = write(tmp, ".env", "A=1\n")
            schema = write(tmp, ".env.example", "A=\n")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = envaudit.main([str(env), str(schema), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["keys_checked"], 1)
