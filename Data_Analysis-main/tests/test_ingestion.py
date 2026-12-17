"""Tests for multi-format ingestion (CSV, TSV, XLSX, XLS, JSON, validation)."""

from __future__ import annotations

import io
import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from core.ingestion import get_excel_sheets, load_dataset


def test_ingest_csv_and_encoding_fallback() -> None:
    csv_bytes = "City,Sales\nSão Paulo,100\nMünchen,200\n".encode("cp1252")
    res = load_dataset(csv_bytes, filename="cities.csv")
    assert res.metadata.file_format == "CSV"
    assert res.metadata.rows == 2
    assert res.metadata.columns == 2
    assert res.metadata.encoding in ("cp1252", "latin-1")
    assert len(res.metadata.warnings) >= 1


def test_ingest_tsv() -> None:
    tsv_bytes = b"Product\tRevenue\nLaptop\t1200\nMouse\t40\n"
    res = load_dataset(tsv_bytes, filename="sales.tsv")
    assert res.metadata.file_format == "TSV"
    assert list(res.df.columns) == ["Product", "Revenue"]
    assert res.df["Revenue"].sum() == 1240


def test_ingest_xlsx_with_sheet_selection(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "workbook.xlsx"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        pd.DataFrame({"a": [1, 2]}).to_excel(writer, sheet_name="First", index=False)
        pd.DataFrame({"b": [10, 20, 30]}).to_excel(writer, sheet_name="Second", index=False)

    sheets = get_excel_sheets(xlsx_path)
    assert sheets == ["First", "Second"]

    res = load_dataset(xlsx_path, sheet_name="Second")
    assert res.metadata.file_format == "XLSX"
    assert res.metadata.sheet_name == "Second"
    assert res.metadata.rows == 3
    assert list(res.df.columns) == ["b"]


def test_ingest_xls_via_mock_excelfile() -> None:
    fake_xls_bytes = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"dummy"

    class FakeExcelFile:
        def __init__(self, *args, **kwargs):
            self.sheet_names = ["Sheet1"]

        def parse(self, sheet_name=None):
            return pd.DataFrame({"x": [1, 2], "y": [3, 4]})

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with (
        patch("core.ingestion.pd.ExcelFile", FakeExcelFile),
        patch("core.ingestion.pd.read_excel", return_value=pd.DataFrame({"x": [1, 2], "y": [3, 4]})),
    ):
        res = load_dataset(fake_xls_bytes, filename="legacy.xls")
        assert res.metadata.file_format == "XLS"
        assert res.metadata.rows == 2


def test_ingest_json_records_split_and_ndjson() -> None:
    # Records + nested dict flattening
    records = [{"id": 1, "meta": {"tier": "gold"}}, {"id": 2, "meta": {"tier": "silver"}}]
    res_rec = load_dataset(json.dumps(records).encode("utf-8"), filename="rec.json")
    assert res_rec.metadata.file_format == "JSON"
    assert res_rec.metadata.rows == 2

    # Split orient
    split_obj = {"columns": ["k", "v"], "data": [["a", 1], ["b", 2]]}
    res_split = load_dataset(json.dumps(split_obj).encode("utf-8"), filename="split.json")
    assert res_split.metadata.json_orient == "split"
    assert res_split.metadata.rows == 2

    # NDJSON
    ndjson = b'{"x": 1, "y": "a"}\n{"x": 2, "y": "b"}\n'
    res_nd = load_dataset(ndjson, filename="lines.json")
    assert res_nd.metadata.json_orient == "lines"
    assert res_nd.metadata.rows == 2


def test_duplicate_columns_and_quote_cleaning() -> None:
    csv_bytes = b'"Game Number", "Game Number", "Game Length"\n1, 2, 30\n3, 4, 25\n'
    res = load_dataset(csv_bytes, filename="dup.csv")
    assert list(res.df.columns) == ["Game Number", "Game Number_2", "Game Length"]
    assert res.metadata.duplicate_columns_renamed


def test_invalid_empty_and_oversized_files() -> None:
    with pytest.raises(ValueError, match="empty"):
        load_dataset(b"", filename="empty.csv")

    with pytest.raises(ValueError, match="zero data rows"):
        load_dataset(b"col_a,col_b\n", filename="headers_only.csv")

    with pytest.raises(ValueError, match="Unsupported file format"):
        load_dataset(b"hello world", filename="malware.exe")

    with pytest.raises(ValueError, match="Malformed JSON"):
        load_dataset(b"{bad json", filename="bad.json")

    with pytest.raises(ValueError, match="exceeds"):
        load_dataset(b"a,b\n" + b"1,2\n" * 500, filename="big.csv", max_mb=0)
