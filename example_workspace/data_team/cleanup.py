"""Data preparation helpers used by import jobs."""

import json
import re


def unique_in_order(values: list[str]) -> list[str]:
    """Remove duplicate values while preserving the order of first appearance."""
    return list(dict.fromkeys(values))


def normalize_header(value: str) -> str:
    """Convert a column header to lowercase words separated by underscores."""
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def parse_json_lines(text: str) -> list[dict]:
    """Read newline-delimited JSON objects, ignoring blank lines."""
    records = [json.loads(line) for line in text.splitlines() if line.strip()]
    if any(not isinstance(record, dict) for record in records):
        raise ValueError("expected JSON objects")
    return records
