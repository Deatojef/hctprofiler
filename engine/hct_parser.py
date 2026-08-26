"""Parse HutchColor HCT reference files (CGATS-like text)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


ROWS = "ABCDEFGHIJKLMNOPQRSTUV"
ROW_INDEX = {letter: i for i, letter in enumerate(ROWS)}


@dataclass
class Patch:
    sample_id: str
    row: str
    column: int
    xyz: tuple[float, float, float]
    lab: tuple[float, float, float]


@dataclass
class HctReference:
    serial: str | None
    measure_date: str | None
    media_manufacturer: str | None
    media_code: str | None
    media_type: str | None
    media_size: str | None
    rows: int
    columns: int
    patches: list[Patch] = field(default_factory=list)
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def patch_map(self) -> dict[str, Patch]:
        return {p.sample_id: p for p in self.patches}


_PATCH_ID = re.compile(r"^([A-V])(\d{1,2})$")


def normalize_patch_id(token: str) -> str:
    match = _PATCH_ID.match(token.strip().upper())
    if not match:
        raise ValueError(f"Unrecognized patch id: {token!r}")
    return f"{match.group(1)}{int(match.group(2)):02d}"


def _clean_lines(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return [line.rstrip() for line in text.split("\n")]


def parse_hct_reference(text: str) -> HctReference:
    lines = _clean_lines(text)
    if not any(line.strip().upper().startswith("HCT") or "BEGIN_DATA" in line.upper() for line in lines[:40]):
        # Still allow generic CGATS with SAMPLE_ID XYZ LAB
        pass

    serial = None
    measure_date = None
    extra: dict[str, str] = {}
    media = {
        "MEDIA_MANUFACTURER": None,
        "MEDIA_CODE": None,
        "MEDIA_TYPE": None,
        "MEDIA_SIZE": None,
    }
    rows = 22
    columns = 29

    format_fields: list[str] = []
    in_format = False
    in_data = False
    patches: list[Patch] = []

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()

        if upper.startswith("REFERENCE FILE") or upper.startswith("REFERENCE_FILE"):
            parts = re.split(r"[\t ]+", line)
            serial = parts[-1].strip() if len(parts) >= 2 else None
            continue
        if upper.startswith("MEASURE_DATE"):
            parts = re.split(r"[\t ]+", line, maxsplit=1)
            measure_date = parts[1].strip() if len(parts) > 1 else None
            continue
        if upper.startswith("ROWS_ALPHA"):
            rows = int(re.split(r"[\t ]+", line)[1])
            continue
        if upper.startswith("COLUMNS_NUMERIC"):
            columns = int(re.split(r"[\t ]+", line)[1])
            continue
        key = re.split(r"[\t ]+", line, maxsplit=1)[0].upper()
        if key in media and not in_data and not in_format:
            parts = re.split(r"[\t ]+", line, maxsplit=1)
            media[key] = parts[1].strip() if len(parts) > 1 else None
            continue

        if upper.startswith("BEGIN_DATA_FORMAT"):
            in_format = True
            continue
        if upper.startswith("END_DATA_FORMAT"):
            in_format = False
            continue
        if in_format:
            format_fields = [tok.upper() for tok in re.split(r"[\t ]+", line) if tok]
            continue

        if upper.startswith("BEGIN_DATA") and "FORMAT" not in upper:
            in_data = True
            continue
        if upper.startswith("END_DATA") and "FORMAT" not in upper:
            in_data = False
            continue
        if not in_data:
            if "\t" in line or "  " in line:
                parts = re.split(r"[\t ]+", line, maxsplit=1)
                if len(parts) == 2 and parts[0].isalpha():
                    extra[parts[0]] = parts[1]
            continue

        tokens = [tok for tok in re.split(r"[\t ]+", line) if tok]
        if len(tokens) < 4:
            continue
        try:
            sample_id = normalize_patch_id(tokens[0])
        except ValueError:
            continue

        values = {field: None for field in format_fields}
        if format_fields:
            for field, token in zip(format_fields, tokens):
                values[field] = token
            sid = values.get("SAMPLE_ID", tokens[0])
            sample_id = normalize_patch_id(str(sid))
            xyz = (
                float(values.get("XYZ_X") or values.get("XYZ_X") or 0),
                float(values.get("XYZ_Y") or 0),
                float(values.get("XYZ_Z") or 0),
            )
            lab = (
                float(values.get("LAB_L") or values.get("LAB_L*") or 0),
                float(values.get("LAB_A") or values.get("LAB_A*") or 0),
                float(values.get("LAB_B") or values.get("LAB_B*") or 0),
            )
            if values.get("XYZ_X") is None and len(tokens) >= 4:
                xyz = tuple(float(t) for t in tokens[1:4])  # type: ignore[assignment]
            if values.get("LAB_L") is None and len(tokens) >= 7:
                lab = tuple(float(t) for t in tokens[4:7])  # type: ignore[assignment]
        else:
            xyz = (float(tokens[1]), float(tokens[2]), float(tokens[3]))
            lab = (
                float(tokens[4]),
                float(tokens[5]),
                float(tokens[6]),
            ) if len(tokens) >= 7 else (0.0, 0.0, 0.0)

        match = _PATCH_ID.match(sample_id)
        assert match
        patches.append(
            Patch(
                sample_id=sample_id,
                row=match.group(1),
                column=int(match.group(2)),
                xyz=(float(xyz[0]), float(xyz[1]), float(xyz[2])),
                lab=(float(lab[0]), float(lab[1]), float(lab[2])),
            )
        )

    if not patches:
        raise ValueError("No HCT patch data found. Check that this is the numbered reference file that shipped with the target.")

    return HctReference(
        serial=serial,
        measure_date=measure_date,
        media_manufacturer=media["MEDIA_MANUFACTURER"],
        media_code=media["MEDIA_CODE"],
        media_type=media["MEDIA_TYPE"],
        media_size=media["MEDIA_SIZE"],
        rows=rows,
        columns=columns,
        patches=patches,
        extra=extra,
    )


def parse_hct_file(path: str) -> HctReference:
    with open(path, "rb") as handle:
        raw = handle.read()
    for encoding in ("utf-8", "latin1", "cp1252"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("latin1")
    return parse_hct_reference(text)
