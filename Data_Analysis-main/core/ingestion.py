"""
core/ingestion.py
-----------------
Multi-format data ingestion engine supporting CSV, TSV, XLSX, XLS, and JSON.
Performs format detection, file validation, size restrictions, encoding fallback,
Excel sheet discovery, JSON orientation handling, column-name normalization,
and duplicate-column deduplication.
"""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, Dict, List, Optional, Tuple, Union

import pandas as pd

from core.config import get_config
from core.logging_utils import log_event
from core.validation import (
    sanitize_filename,
    validate_dataframe_nonempty,
    validate_file_size,
)

SUPPORTED_EXTENSIONS = (".csv", ".tsv", ".xlsx", ".xls", ".json")
CSV_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
JSON_ORIENTATIONS = ("auto", "records", "columns", "index", "split", "values")


@dataclass
class DatasetMetadata:
    """Metadata describing an ingested dataset."""

    filename: str
    file_format: str
    file_size_bytes: int
    file_size_display: str
    rows: int
    columns: int
    status: str = "Loaded"
    encoding: Optional[str] = None
    sheet_name: Optional[str] = None
    available_sheets: List[str] = field(default_factory=list)
    json_orient: Optional[str] = None
    duplicate_columns_renamed: Dict[str, str] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)


@dataclass
class IngestionResult:
    """Validated DataFrame along with ingestion metadata and preview."""

    df: pd.DataFrame
    metadata: DatasetMetadata
    preview: pd.DataFrame


def format_bytes(size_bytes: int) -> str:
    """Return human-readable file size."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 ** 2:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024 ** 3:
        return f"{size_bytes / (1024 ** 2):.2f} MB"
    return f"{size_bytes / (1024 ** 3):.2f} GB"


def _read_source_bytes(
    source: Union[str, Path, BinaryIO, bytes],
    filename: Optional[str] = None,
) -> Tuple[bytes, str]:
    """Read raw bytes and resolve a safe filename from a Path or file-like object."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists() or not path.is_file():
            raise ValueError(f"Dataset file not found: {path.name}")
        raw = path.read_bytes()
        resolved_name = sanitize_filename(filename or path.name)
        return raw, resolved_name

    if isinstance(source, bytes):
        return source, sanitize_filename(filename or "dataset.csv")

    pos = source.tell() if hasattr(source, "tell") else None
    if hasattr(source, "seek"):
        source.seek(0)
    raw = source.read()
    if pos is not None and hasattr(source, "seek"):
        source.seek(pos)
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    inferred_name = getattr(source, "name", None) or filename or "dataset.csv"
    return raw, sanitize_filename(inferred_name)


def detect_format(filename: str, raw_bytes: Optional[bytes] = None) -> str:
    """Detect format ('csv', 'tsv', 'xlsx', 'xls', 'json') from extension or content."""
    ext = Path(filename).suffix.lower()
    mapping = {
        ".csv": "csv",
        ".tsv": "tsv",
        ".txt": "csv",
        ".xlsx": "xlsx",
        ".xlsm": "xlsx",
        ".xls": "xls",
        ".json": "json",
    }
    if ext in mapping:
        return mapping[ext]

    if raw_bytes:
        head = raw_bytes[:1024].lstrip()
        if head.startswith((b"{", b"[")):
            return "json"
        if raw_bytes[:4] == b"PK\x03\x04":
            return "xlsx"
        if raw_bytes[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            return "xls"
        if b"\t" in head and b"," not in head:
            return "tsv"

    raise ValueError(
        f"Unsupported file format for '{filename}'. Supported formats: CSV, TSV, XLSX, XLS, JSON."
    )


def get_excel_sheets(
    source: Union[str, Path, BinaryIO, bytes],
    filename: Optional[str] = None,
) -> List[str]:
    """Return sheet names for an Excel workbook without loading all rows."""
    raw, resolved_name = _read_source_bytes(source, filename)
    fmt = detect_format(resolved_name, raw)
    if fmt not in ("xlsx", "xls"):
        return []
    engine = "openpyxl" if fmt == "xlsx" else "xlrd"
    try:
        with pd.ExcelFile(io.BytesIO(raw), engine=engine) as xls:
            return list(xls.sheet_names)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Could not inspect Excel sheets: {exc}") from exc


def normalize_column_names(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str], List[str]]:
    """
    Strip stray quotes/whitespace from column names, replace blank names,
    and deduplicate repeated column names deterministically.
    """
    warnings: List[str] = []
    renamed_duplicates: Dict[str, str] = {}
    seen: Dict[str, int] = {}
    new_cols: List[str] = []

    for idx, raw_col in enumerate(df.columns):
        cleaned = str(raw_col).strip().strip('"').strip("'").strip()
        if not cleaned:
            cleaned = f"column_{idx + 1}"

        if cleaned in seen:
            seen[cleaned] += 1
            deduped = f"{cleaned}_{seen[cleaned]}"
            while deduped in seen:
                seen[cleaned] += 1
                deduped = f"{cleaned}_{seen[cleaned]}"
            seen[deduped] = 1
            renamed_duplicates[f"{cleaned} (col #{idx + 1})"] = deduped
            new_cols.append(deduped)
        else:
            seen[cleaned] = 1
            new_cols.append(cleaned)

    if renamed_duplicates:
        warnings.append(
            f"Detected and renamed {len(renamed_duplicates)} duplicate column(s): "
            + ", ".join(f"{k} -> {v}" for k, v in renamed_duplicates.items())
        )

    out = df.copy()
    out.columns = new_cols
    return out, renamed_duplicates, warnings


def _load_delimited(raw: bytes, sep: str) -> Tuple[pd.DataFrame, str, List[str]]:
    """Read CSV or TSV with encoding fallback."""
    warnings: List[str] = []
    last_err: Optional[Exception] = None
    for enc in CSV_ENCODINGS:
        try:
            df = pd.read_csv(
                io.BytesIO(raw),
                sep=sep,
                encoding=enc,
                low_memory=False,
            )
            if enc not in ("utf-8", "utf-8-sig"):
                warnings.append(f"Decoded text file using fallback encoding '{enc}'.")
            return df, enc, warnings
        except UnicodeDecodeError as exc:
            last_err = exc
            continue
        except pd.errors.EmptyDataError as exc:
            raise ValueError("The uploaded delimited file contains no data or headers.") from exc
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Could not parse delimited file: {exc}") from exc

    raise ValueError(
        f"Unable to decode file using supported encodings ({', '.join(CSV_ENCODINGS)}): {last_err}"
    )


def _validate_xlsx_zip_safety(raw: bytes, max_uncompressed_mb: int = 250) -> None:
    """Guard against corrupted or ZIP-bomb XLSX archives before openpyxl parsing."""
    buf = io.BytesIO(raw)
    if not zipfile.is_zipfile(buf):
        raise ValueError("The uploaded XLSX file is not a valid ZIP-based Excel workbook.")
    buf.seek(0)
    try:
        with zipfile.ZipFile(buf, "r") as zf:
            total_uncompressed = sum(info.file_size for info in zf.infolist())
            max_bytes = max_uncompressed_mb * 1024 * 1024
            if total_uncompressed > max_bytes:
                raise ValueError(
                    f"Excel archive uncompressed size ({total_uncompressed / (1024 * 1024):.1f} MB) "
                    f"exceeds safety limit ({max_uncompressed_mb} MB)."
                )
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Corrupted XLSX archive: {exc}") from exc


def _load_excel(
    raw: bytes,
    fmt: str,
    sheet_name: Optional[str] = None,
) -> Tuple[pd.DataFrame, str, List[str], List[str]]:
    """Read XLSX or XLS workbook with sheet discovery."""
    if fmt == "xlsx":
        _validate_xlsx_zip_safety(raw)
    engine = "openpyxl" if fmt == "xlsx" else "xlrd"
    warnings: List[str] = []
    try:
        with pd.ExcelFile(io.BytesIO(raw), engine=engine) as xls:
            sheets = list(xls.sheet_names)
            if not sheets:
                raise ValueError("The Excel workbook contains no sheets.")
            target_sheet = sheet_name if sheet_name in sheets else sheets[0]
            if sheet_name and sheet_name not in sheets:
                warnings.append(
                    f"Requested sheet '{sheet_name}' not found; loaded '{target_sheet}' instead."
                )
            df = pd.read_excel(io.BytesIO(raw), sheet_name=target_sheet, engine=engine)
            return df, target_sheet, sheets, warnings
    except ValueError:
        raise
    except ImportError as exc:
        raise ValueError(
            f"Missing Excel reader dependency ({engine}). Install requirements.txt."
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Could not read Excel file ({fmt.upper()}): {exc}") from exc


def _flatten_unhashable_cells(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """Convert nested dict/list cell values (common in JSON) to JSON strings for Arrow/Pandas safety."""
    warnings: List[str] = []
    out = df.copy()
    converted_cols: List[str] = []
    for col in out.columns:
        if out[col].dtype == object:
            has_nested = out[col].dropna().map(lambda v: isinstance(v, (dict, list))).any()
            if has_nested:
                out[col] = out[col].map(
                    lambda v: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                )
                converted_cols.append(str(col))
    if converted_cols:
        warnings.append(
            f"Serialized nested JSON objects/arrays in column(s): {', '.join(converted_cols)}"
        )
    return out, warnings


def _load_json(raw: bytes, orient: str = "auto") -> Tuple[pd.DataFrame, str, List[str]]:
    """Read JSON with automatic or explicit orientation handling and NDJSON fallback."""
    warnings: List[str] = []
    try:
        text = raw.decode("utf-8-sig", errors="strict") if raw.startswith(b"\xef\xbb\xbf") else raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
        warnings.append("Decoded JSON file using fallback encoding 'latin-1'.")

    if orient != "auto" and orient in JSON_ORIENTATIONS:
        try:
            df = pd.read_json(io.StringIO(text), orient=orient)
            df, nested_warn = _flatten_unhashable_cells(df)
            return df, orient, warnings + nested_warn
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Could not parse JSON using orientation '{orient}': {exc}") from exc

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        try:
            df = pd.read_json(io.StringIO(text), lines=True)
            df, nested_warn = _flatten_unhashable_cells(df)
            warnings.append("Detected newline-delimited JSON (NDJSON).")
            return df, "lines", warnings + nested_warn
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Malformed JSON file: {exc}") from exc

    if isinstance(parsed, list):
        if not parsed:
            raise ValueError("The uploaded JSON array is empty.")
        if all(isinstance(item, dict) for item in parsed):
            df = pd.json_normalize(parsed)
            df, nested_warn = _flatten_unhashable_cells(df)
            return df, "records", warnings + nested_warn
        df = pd.DataFrame(parsed)
        df, nested_warn = _flatten_unhashable_cells(df)
        return df, "values", warnings + nested_warn

    if isinstance(parsed, dict):
        if not parsed:
            raise ValueError("The uploaded JSON object is empty.")
        if {"columns", "data"}.issubset(parsed.keys()) and isinstance(parsed["data"], list):
            df = pd.DataFrame(parsed["data"], columns=parsed["columns"], index=parsed.get("index"))
            df, nested_warn = _flatten_unhashable_cells(df)
            return df, "split", warnings + nested_warn
        for candidate in ("columns", "index"):
            try:
                df = pd.read_json(io.StringIO(text), orient=candidate)
                if not df.empty:
                    df, nested_warn = _flatten_unhashable_cells(df)
                    return df, candidate, warnings + nested_warn
            except Exception:  # noqa: BLE001
                continue
        for k, v in parsed.items():
            if isinstance(v, list) and v and all(isinstance(item, dict) for item in v):
                df = pd.json_normalize(v)
                df, nested_warn = _flatten_unhashable_cells(df)
                warnings.append(f"Extracted record list from top-level key '{k}'.")
                return df, f"nested:{k}", warnings + nested_warn
        df = pd.json_normalize([parsed])
        df, nested_warn = _flatten_unhashable_cells(df)
        return df, "single_record", warnings + nested_warn

    raise ValueError("JSON root must be an array of records or a tabular object.")


def load_dataset(
    source: Union[str, Path, BinaryIO, bytes],
    filename: Optional[str] = None,
    *,
    sheet_name: Optional[str] = None,
    json_orient: str = "auto",
    max_mb: Optional[int] = None,
) -> IngestionResult:
    """
    Ingest and validate a dataset from CSV, TSV, XLSX, XLS, or JSON.

    Raises ValueError on validation, size, format, or parsing failures.
    """
    cfg = get_config()
    effective_max_mb = max_mb if max_mb is not None else cfg.max_upload_mb

    raw, resolved_name = _read_source_bytes(source, filename)
    validate_file_size(len(raw), effective_max_mb)
    fmt = detect_format(resolved_name, raw)

    warnings: List[str] = []
    encoding: Optional[str] = None
    selected_sheet: Optional[str] = None
    sheets: List[str] = []
    used_orient: Optional[str] = None

    if fmt == "csv":
        df, encoding, warn = _load_delimited(raw, sep=",")
        warnings.extend(warn)
    elif fmt == "tsv":
        df, encoding, warn = _load_delimited(raw, sep="\t")
        warnings.extend(warn)
    elif fmt in ("xlsx", "xls"):
        df, selected_sheet, sheets, warn = _load_excel(raw, fmt, sheet_name=sheet_name)
        warnings.extend(warn)
    elif fmt == "json":
        df, used_orient, warn = _load_json(raw, orient=json_orient)
        warnings.extend(warn)
    else:
        raise ValueError(f"Unsupported format: {fmt}")

    validate_dataframe_nonempty(df)

    df, dup_renamed, col_warnings = normalize_column_names(df)
    warnings.extend(col_warnings)

    metadata = DatasetMetadata(
        filename=resolved_name,
        file_format=fmt.upper(),
        file_size_bytes=len(raw),
        file_size_display=format_bytes(len(raw)),
        rows=int(df.shape[0]),
        columns=int(df.shape[1]),
        status="Loaded",
        encoding=encoding,
        sheet_name=selected_sheet,
        available_sheets=sheets,
        json_orient=used_orient,
        duplicate_columns_renamed=dup_renamed,
        warnings=warnings,
    )

    log_event(
        "dataset_ingested",
        filename=metadata.filename,
        file_format=metadata.file_format,
        rows=metadata.rows,
        columns=metadata.columns,
        size_bytes=metadata.file_size_bytes,
        warnings_count=len(warnings),
    )

    return IngestionResult(df=df, metadata=metadata, preview=df.head(100))


def list_sample_datasets(data_dir: Path) -> List[Path]:
    """Return sorted list of supported sample dataset files in data_dir."""
    if not data_dir.exists() or not data_dir.is_dir():
        return []
    files = [
        p
        for p in data_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return sorted(files, key=lambda p: p.name.lower())
