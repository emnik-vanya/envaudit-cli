"""Audit .env files against a required-key schema."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

EXPORT_PREFIX = "export "
QUOTE_CHARS = {"'", '"'}


class EnvFormatError(ValueError):
    """Raised when a .env line cannot be parsed."""

    def __init__(self, line_number: int, detail: str) -> None:
        super().__init__(f"line {line_number}: {detail}")
        self.line_number = line_number
        self.detail = detail


@dataclass(frozen=True)
class Issue:
    code: str
    key: str
    detail: str

    def as_dict(self) -> dict:
        return {"code": self.code, "key": self.key, "detail": self.detail}


@dataclass
class Report:
    issues: list = field(default_factory=list)
    keys_checked: int = 0

    @property
    def ok(self) -> bool:
        return not self.issues

    def as_dict(self) -> dict:
        return {
            "ok": self.ok,
            "keys_checked": self.keys_checked,
            "issues": [issue.as_dict() for issue in self.issues],
        }


def _clean_value(raw: str) -> str:
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in QUOTE_CHARS:
        return raw[1:-1]
    for marker in (" #", "\t#"):
        index = raw.find(marker)
        if index != -1:
            raw = raw[:index]
    return raw.strip()


def parse_env(text: str) -> dict:
    values: dict = {}
    for number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(EXPORT_PREFIX):
            line = line[len(EXPORT_PREFIX):].strip()
        if "=" not in line:
            raise EnvFormatError(number, "missing '='")
        key, _, raw_value = line.partition("=")
        key = key.strip()
        if not key:
            raise EnvFormatError(number, "empty key")
        values[key] = _clean_value(raw_value.strip())
    return values


def audit(actual: dict, schema: list, *, allow_empty: bool = False, ignore_extra: bool = False) -> Report:
    report = Report(keys_checked=len(schema))
    for key in schema:
        if key not in actual:
            report.issues.append(Issue("missing", key, "key not present"))
        elif actual[key] == "" and not allow_empty:
            report.issues.append(Issue("empty", key, "value is empty"))
    if not ignore_extra:
        for key in actual:
            if key not in schema:
                report.issues.append(Issue("extra", key, "key not in schema"))
    return report


def render_text(report: Report) -> list:
    if report.ok:
        return [f"ok: {report.keys_checked} required keys present"]
    lines = [f"{issue.code:<7} {issue.key}: {issue.detail}" for issue in report.issues]
    lines.append(f"{len(report.issues)} issue(s) across {report.keys_checked} required keys")
    return lines


def load(path) -> dict:
    return parse_env(Path(path).read_text(encoding="utf-8"))


def run(env_path, schema_path, *, allow_empty: bool = False, ignore_extra: bool = False) -> Report:
    actual = load(env_path)
    schema = load(schema_path)
    return audit(actual, list(schema), allow_empty=allow_empty, ignore_extra=ignore_extra)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="envaudit",
        description="Diff a .env file against a required-key schema.",
    )
    parser.add_argument("env_file", help=".env file to inspect")
    parser.add_argument("schema_file", help="schema file, usually .env.example")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--allow-empty", action="store_true", help="do not flag empty values")
    parser.add_argument("--ignore-extra", action="store_true", help="do not flag keys outside the schema")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run(
            args.env_file,
            args.schema_file,
            allow_empty=args.allow_empty,
            ignore_extra=args.ignore_extra,
        )
    except (EnvFormatError, OSError) as exc:
        print(f"envaudit: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
    else:
        for line in render_text(report):
            print(line)
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
