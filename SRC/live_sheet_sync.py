from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path
from typing import Any, Mapping

import gspread
import pandas as pd
from google.oauth2.service_account import Credentials


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "raw"
MANIFEST_FILE = DATA_DIR / "_manifest.csv"
CREDENTIALS_FILE = ROOT / "credentials.json"
SHEET_ID_FILE = ROOT / "sheet_id.txt"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]

# Only inputs the owner edits by hand are synced from the live workbook.
# Classification, PVI, baselines, preference evidence and IDEOLOGY are built by
# scripts in this repository, so they always come from the committed files; a
# stale workbook copy must never replace them at startup.
PRODUCTION_SYNC_CSV_FILES = frozenset(
    {
        "Classification.csv",
        "SEAT_HELPER.csv",
        "ROSTER_2028.csv",
        "SEAT_METADATA.csv",
        "PARAMS.csv",
        "FORECAST PARAMS.csv",
        "DISPLAY PARAMS.csv",
        "SEAT_SHRINKAGE_OVERRIDES.csv",
        "CATEGORY_FLOW_OVERRIDES.csv",
        "SEAT_ADJUSTMENTS.csv",
        "POLL_AGGREGATE.csv",  # opening primaries only (17 Dec 2026)
    }
)
# Generated model inputs: repository only, never synced by default.
REPO_ONLY_CSV_FILES = frozenset(
    {
        "CANDIDATE_CLASSIFICATION.csv",
        "CATEGORY_PREF_FLOWS_LONG.csv",
        "CATEGORY_SCENARIO_STATS.csv",
        "BASELINE_PRIMARY_BY_STATE.csv",
        "BASELINE_RESULTS_BY_SEAT.csv",
        "BASELINE_SEATS_BY_STATE.csv",
        "PARTISAN_VOTE_INDEX.csv",
        "IDEOLOGY.csv",
        "SIPHON.csv",
        "Proj_2CP.csv",
        *{
            f"PREF_MATRIX_{state}.csv"
            for state in ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"]
        },
    }
)
# Synced files whose values change model results (display settings and opening poll defaults excluded).
# A difference from the committed release is reported to the app.
MODEL_AFFECTING_SYNC_FILES = PRODUCTION_SYNC_CSV_FILES - {"DISPLAY PARAMS.csv", "POLL_AGGREGATE.csv"}


def _read_rows(path: Path) -> list[list[str]] | None:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (FileNotFoundError, OSError):
        return None
    return list(csv.reader(io.StringIO(text)))


def _normalise_rows(rows: list[list[Any]]) -> list[tuple[str, ...]]:
    out = []
    for row in rows:
        cells = []
        for cell in row:
            value = "" if cell is None else str(cell).strip()
            if value.upper() in {"TRUE", "FALSE"}:
                # Sheets displays booleans as TRUE/FALSE; committed CSVs may say True/False.
                value = value.upper()
            try:
                number = float(value.rstrip("%"))
                if value.endswith("%"):
                    number /= 100
                value = repr(round(number, 9))
            except ValueError:
                pass
            cells.append(value)
        while cells and cells[-1] == "":
            cells.pop()
        if cells:
            out.append(tuple(cells))
    return out


# Committed inputs as shipped with this release, read once before any sync
# overwrites them in this process.
_COMMITTED_ROWS = {
    name: _read_rows(DATA_DIR / name) for name in sorted(MODEL_AFFECTING_SYNC_FILES)
}


# Run settings change only draw count and reporting, not the model itself.
RUN_SETTING_KEYS = frozenset({"SIMULATIONS", "SEED", "LOWER_QUANTILE", "UPPER_QUANTILE"})


def _model_rows(csv_filename: str, rows: list[tuple[str, ...]]) -> list[tuple[str, ...]]:
    if csv_filename != "FORECAST PARAMS.csv":
        return rows
    return [row for row in rows if not (len(row) > 1 and row[1].upper() in RUN_SETTING_KEYS)]


def first_difference(csv_filename: str, values: list[list[Any]]) -> str | None:
    """Describe the first cell where the Sheet differs from the release, if any."""
    committed = _COMMITTED_ROWS.get(csv_filename)
    if committed is None:
        return None
    sheet = _model_rows(csv_filename, _normalise_rows(values))
    release = _model_rows(csv_filename, _normalise_rows(committed))
    if sheet == release:
        return None
    for index, (sheet_row, release_row) in enumerate(zip(sheet, release)):
        if sheet_row != release_row:
            label = sheet_row[0] if sheet_row else f"row {index + 1}"
            for column in range(max(len(sheet_row), len(release_row))):
                left = sheet_row[column] if column < len(sheet_row) else ""
                right = release_row[column] if column < len(release_row) else ""
                if left != right:
                    header = release[0][column] if release and column < len(release[0]) else f"column {column + 1}"
                    return f"{label}, {header}: Sheet '{left}' vs release '{right}'"
    return f"Sheet has {len(sheet)} filled rows, release has {len(release)}"


def repo_difference(csv_filename: str, values: list[list[Any]]) -> bool:
    return first_difference(csv_filename, values) is not None


SYNC_BATCH_SIZE = 10


def _secret_get(secrets: Mapping[str, Any] | None, key: str, default: Any = None) -> Any:
    if secrets is None:
        return default
    try:
        return secrets.get(key, default)
    except Exception:
        try:
            return secrets[key]
        except Exception:
            return default


def _as_dict(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if isinstance(value, dict):
        return dict(value)
    try:
        return dict(value)
    except Exception:
        return None


def resolve_sheet_id(secrets=None):
    value = os.environ.get('FEDERAL_TESTING_SHEET_ID') or _secret_get(secrets,'FEDERAL_TESTING_SHEET_ID')
    return str(value).strip() if value else SHEET_ID_FILE.read_text().strip()


def resolve_credentials(secrets: Mapping[str, Any] | None = None) -> Credentials | None:
    raw_json = os.environ.get("FEDERAL_IRV_GOOGLE_CREDENTIALS_JSON")
    if raw_json:
        info = json.loads(raw_json)
        return Credentials.from_service_account_info(info, scopes=SCOPES)

    for key in ["gcp_service_account", "google_service_account", "service_account"]:
        info = _as_dict(_secret_get(secrets, key))
        if info:
            return Credentials.from_service_account_info(info, scopes=SCOPES)

    # Also support putting service-account fields at the top level of st.secrets.
    top_level = _as_dict(secrets)
    if top_level and {"client_email", "private_key"}.issubset(top_level):
        return Credentials.from_service_account_info(top_level, scopes=SCOPES)

    if CREDENTIALS_FILE.exists():
        return Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=SCOPES)

    return None


def load_manifest() -> list[tuple[str, str]]:
    manifest = pd.read_csv(MANIFEST_FILE)
    required = {"sheet_name", "csv_file"}
    if not required.issubset(manifest.columns):
        raise ValueError(f"{MANIFEST_FILE} must contain columns: {', '.join(sorted(required))}")

    rows = []
    for _, row in manifest.iterrows():
        sheet_name = str(row["sheet_name"] or "").strip()
        csv_file = str(row["csv_file"] or "").strip()
        if sheet_name and csv_file:
            rows.append((sheet_name, csv_file))
    return rows


def sync_inputs_from_google_sheet(
    secrets: Mapping[str, Any] | None = None,
    only_tabs: set[str] | None = None,
) -> dict[str, Any]:
    try:
        sheet_id = resolve_sheet_id(secrets)
        creds = resolve_credentials(secrets)
    except Exception as exc:
        return {
            "ok": False,
            "synced": 0,
            "skipped": [],
            "errors": [f"Google Sheet configuration: {exc}"],
            "message": "Google Sheet sync unavailable; using committed CSV inputs",
        }

    if not sheet_id or creds is None:
        missing = []
        if not sheet_id:
            missing.append("sheet id")
        if creds is None:
            missing.append("Google service-account credentials")
        return {
            "ok": False,
            "synced": 0,
            "skipped": [],
            "errors": [],
            "message": "Missing " + " and ".join(missing),
        }

    try:
        gc = gspread.authorize(creds)
        sheet = gc.open_by_key(sheet_id)
        files = load_manifest()
        available_tabs = {worksheet.title for worksheet in sheet.worksheets()}
    except Exception as exc:
        return {
            "ok": False,
            "synced": 0,
            "skipped": [],
            "errors": [f"Google Sheet connection: {exc}"],
            "message": "Google Sheet sync unavailable; using committed CSV inputs",
        }
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if only_tabs:
        selected_files = [
            (tab_name, csv_filename)
            for tab_name, csv_filename in files
            if tab_name in only_tabs or csv_filename in only_tabs
        ]
    else:
        selected_files = [
            (tab_name, csv_filename)
            for tab_name, csv_filename in files
            if csv_filename in PRODUCTION_SYNC_CSV_FILES
        ]

    skipped = [
        tab_name for tab_name, _ in selected_files if tab_name not in available_tabs
    ]
    selected_files = [
        (tab_name, csv_filename)
        for tab_name, csv_filename in selected_files
        if tab_name in available_tabs
    ]

    synced = 0
    errors = []
    repo_differences = []
    difference_details = {}
    for start in range(0, len(selected_files), SYNC_BATCH_SIZE):
        batch = selected_files[start : start + SYNC_BATCH_SIZE]
        ranges = [
            f"'{tab_name.replace(chr(39), chr(39) * 2)}'"
            for tab_name, _ in batch
        ]
        try:
            response = sheet.values_batch_get(ranges)
            value_ranges = response.get("valueRanges", [])
            if len(value_ranges) != len(batch):
                raise ValueError(
                    f"Google returned {len(value_ranges)} ranges for {len(batch)} requested tabs"
                )
            for (tab_name, csv_filename), value_range in zip(batch, value_ranges):
                values = value_range.get("values", [])
                if csv_filename in MODEL_AFFECTING_SYNC_FILES:
                    detail = first_difference(csv_filename, values)
                    if detail:
                        repo_differences.append(tab_name)
                        difference_details[tab_name] = detail
                pd.DataFrame(values).to_csv(
                    DATA_DIR / csv_filename,
                    index=False,
                    header=False,
                    lineterminator="\r\n",
                )
                synced += 1
        except Exception as exc:
            errors.append(f"{', '.join(tab for tab, _ in batch)}: {exc}")

    return {
        "ok": len(errors) == 0 and not skipped,
        "synced": synced,
        "skipped": skipped,
        "errors": errors,
        "repo_differences": sorted(repo_differences),
        "repo_difference_details": difference_details,
        "message": f"Synced {synced} Google Sheet tabs",
    }
