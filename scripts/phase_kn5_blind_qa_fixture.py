"""Contract probe. It only reads fixtures created inside its own disposable directory."""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import stat
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory


class ContractStop(Exception):
    """Closed failure codes can be logged without reporting raw fields or values."""


_CONFIG = Path(__file__).resolve().parents[1] / "config" / "K_N5_Blind_QA_Pre_Input_Output_Contract.json"
_YEARS = {2022, 2023, 2024, 2025}
_GAME = re.compile(r"TEST-G[0-9]{4}")
_TICKET = re.compile(r"TEST-R[0-9]{4}")
_ROW_CODES = {"yes", "no", "unknown"}
_SWING_CLASSES = {"swing", "take", "unknown"}
_U_BINS = {"below_zero", "zero_or_above", "unknown"}
_RELEASE_NAMES = {"report.json": "aggregate_report", "audit.jsonl": "audit_log"}


def _bounds(value: float, width: float, end: float | None = None) -> tuple[float, float]:
    lower = math.floor((value + 1e-12) / width) * width
    if end is not None and lower >= end:
        lower = end - width
    upper = lower + width
    if end is not None:
        upper = min(upper, end)
    return round(lower, 6), round(upper, 6)


class FixtureSession:
    """No CLI, production roots, external data readers, or real QA mode."""

    def __init__(self) -> None:
        self.contract = json.loads(_CONFIG.read_text(encoding="utf-8"))
        self._work = TemporaryDirectory(prefix="kn5-qa-fixture-")
        self.root = Path(self._work.name).resolve()
        self._dir_fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        self._log: list[dict] = []
        self._issued: dict[str, dict[str, tuple]] = {}
        self.stopped = False
        self.report_written = False

    def __enter__(self) -> FixtureSession:
        return self

    def __exit__(self, *_exc) -> None:
        os.close(self._dir_fd)
        self._work.cleanup()

    def _audit(self, step: str, decision: str, code: str) -> None:
        self._log.append(dict(step=step, decision=decision, code=code))

    def _stop(self, step: str, code: str) -> None:
        self.stopped = True
        self._audit(step, "deny", code)
        raise ContractStop(code)

    def _check_open(self, step: str) -> None:
        if self.stopped:
            raise ContractStop("SESSION_STOPPED")
        if self.contract["prototype"]["mode"] != "synthetic_only" or any(self.contract["approval"].values()):
            self._stop(step, "MODE_DENIED")

    def _read_bytes(self, fixture_name: str) -> bytes:
        descriptor = os.open(fixture_name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self._dir_fd)
        with os.fdopen(descriptor, "rb") as stream:
            identity = os.fstat(stream.fileno())
            maximum = self.contract["prototype"]["max_bytes_per_fixture"]
            if not stat.S_ISREG(identity.st_mode) or identity.st_nlink != 1 or identity.st_size > maximum:
                self._stop("input", "FILE_BOUNDARY")
            payload = stream.read(maximum + 1)
            if len(payload) > maximum:
                self._stop("input", "FILE_BOUNDARY")
        return payload

    def read_fixture(self, fixture_name: str, lane: str) -> list[dict[str, str]]:
        self._check_open("input")
        allowlist = self.contract["prototype"]["allowlist"]
        contract = allowlist.get(fixture_name) if isinstance(fixture_name, str) else None
        if contract is None or lane != contract["lane"]:
            self._stop("input", "INPUT_DENIED")
        try:
            payload = self._read_bytes(fixture_name)
            table = csv.DictReader(io.StringIO(payload.decode("utf-8"), newline=""), strict=True)
            if table.fieldnames != contract["columns"]:
                self._stop("input", "SCHEMA_DENIED")
            records = list(table)
            if not records or any(None in row or any(v is None for v in row.values()) for row in records):
                self._stop("input", "SCHEMA_DENIED")
            self._validate_fixture_values(lane, records)
        except (OSError, UnicodeError, csv.Error):
            self._stop("input", "READ_DENIED")
        self._audit("input", "allow", "FIXTURE_ACCEPTED")
        return records

    def _validate_fixture_values(self, lane: str, rows: list[dict[str, str]]) -> None:
        years = {str(n) for n in _YEARS}
        if any(row["year"] not in years for row in rows):
            self._stop("input", "PARTITION_DENIED")
        if lane == "split":
            for row in rows:
                if not _GAME.fullmatch(row["synthetic_game_id"]):
                    self._stop("input", "SCHEMA_DENIED")
                if row["split"] not in {"reference_fit", "reference_calibration", "confirm"}:
                    self._stop("input", "PARTITION_DENIED")
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", row["last_seen_date"]):
                    self._stop("input", "SCHEMA_DENIED")
            return
        token = "fixture_pair" if lane == "measurement" else "fixture_opportunity"
        if any(not _TICKET.fullmatch(row[token]) for row in rows) or len({row[token] for row in rows}) != len(rows):
            self._stop("input", "SCHEMA_DENIED")
        if lane == "measurement":
            if any(row[key] not in _SWING_CLASSES for row in rows for key in ("reconstructed", "independent_reference")):
                self._stop("input", "SCHEMA_DENIED")
        elif any(
            any(row[key] not in _ROW_CODES for key in ("has_next_opportunity", "history_complete", "classifiable_flag"))
            or row["u_bin"] not in _U_BINS for row in rows
        ):
            self._stop("input", "SCHEMA_DENIED")

    def validate_fixed_split(self) -> None:
        records = self.read_fixture("split_games.csv", "split")
        groups = {"reference_fit": [], "reference_calibration": [], "confirm": []}
        identifiers = set()
        for row in records:
            key = row["synthetic_game_id"]
            if key in identifiers:
                self._stop("split", "SPLIT_OVERLAP")
            identifiers.add(key)
            block = row["split"]
            try:
                day = date.fromisoformat(row["last_seen_date"])
            except ValueError:
                self._stop("split", "TIME_DENIED")
            year = int(row["year"])
            if day.year != year or (block == "confirm" and year == 2022) or (block != "confirm" and year != 2022):
                self._stop("split", "TIME_DENIED")
            groups[block].append(day)
        fit, calibration, confirm = (groups[k] for k in ("reference_fit", "reference_calibration", "confirm"))
        if not fit or not calibration or not confirm or max(fit) >= min(calibration) or max(calibration) >= min(confirm):
            self._stop("split", "TIME_DENIED")
        self._audit("split", "allow", "SPLIT_ACCEPTED")

    def aggregate_fixture(self, year: int, metric_id: str, numerator: int, denominator: int, games: int) -> dict:
        self._check_open("aggregate")
        release = self.contract["release"]
        kind = release["synthetic_metrics"].get(metric_id)
        if (
            self.report_written or type(year) is not int or year not in _YEARS or kind is None
            or any(type(x) is not int for x in (numerator, denominator, games))
            or not 0 <= numerator <= denominator <= 10**6 or not 0 <= games <= denominator
        ):
            self._stop("aggregate", "OUTPUT_DENIED")
        minimum = release["minimum_cell"]
        eligible = games >= release["minimum_underlying_games"] and numerator >= minimum
        if kind == "rate":
            eligible &= denominator - numerator >= minimum
            if metric_id == "swing_measurement_agreement":
                eligible &= denominator >= release["measurement_agreement_minimum_pairs_proposal"]
        status, interval = "withheld", (None, None)
        if eligible:
            status = "released"
            if kind == "count":
                interval = _bounds(numerator, release["count_interval_width"])
            else:
                interval = _bounds(numerator / denominator, release["unit_interval_width"], 1.)
        row = dict(year=year, metric_id=metric_id, status=status, lower=interval[0], upper=interval[1])
        key = f"{year}:{metric_id}"
        if key in self._issued:
            self._stop("aggregate", "RELEASE_REPEAT")
        self._issued[key] = tuple(sorted(row.items()))
        return row

    def write_report(self, rows: list[dict]) -> None:
        self._check_open("output")
        if self.report_written:
            self._stop("output", "RELEASE_REPEAT")
        keys = set(self.contract["release"]["closed_record_keys"])
        accepted = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != keys or any(type(v) not in {str, int, float, type(None)} for v in row.values()):
                self._stop("output", "OUTPUT_DENIED")
            if type(row["year"]) is not int or not isinstance(row["metric_id"], str):
                self._stop("output", "OUTPUT_DENIED")
            identifier = f'{row["year"]}:{row["metric_id"]}'
            if identifier in accepted or self._issued.get(identifier) != tuple(sorted(row.items())):
                self._stop("output", "OUTPUT_DENIED")
            accepted.add(identifier)
        if not accepted or accepted != set(self._issued):
            self._stop("output", "OUTPUT_DENIED")
        self._write_exclusive("report.json", json.dumps(rows, ensure_ascii=True, allow_nan=False))
        self.report_written = True
        self._audit("output", "allow", "AGGREGATE_WRITTEN")

    def write_audit(self) -> None:
        payload = "".join(json.dumps(row, ensure_ascii=True) + "\n" for row in self._log)
        self._write_exclusive("audit.jsonl", payload)

    def _write_exclusive(self, leaf: str, payload: str) -> None:
        if leaf not in _RELEASE_NAMES:
            self._stop("output", "OUTPUT_DENIED")
        try:
            with TemporaryDirectory(dir=self.root) as held:
                staged = Path(held) / "staged"
                staged.touch(mode=0o600, exist_ok=False)
                with staged.open("w", encoding="utf-8") as stream:
                    stream.write(payload)
                os.link(staged, leaf, dst_dir_fd=self._dir_fd, follow_symlinks=False)
        except OSError:
            self._stop("output", "WRITE_DENIED")
