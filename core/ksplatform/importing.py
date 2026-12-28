"""Reads the response files people actually have: Excel's CSV with semicolons, tabs,
.xlsx, files with a column of student names or codes.

A CSV that is already plain (item ids, then rows of 0 and 1) is kept byte for byte, so
its hash is the hash of the file. Anything else is written as such a CSV, and that is
what analyses and other services get: a column that names the students never goes into
it, it is returned apart, for the owner of the data only.
"""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass, field

from .datasets import DatasetError, ResponseDataset
from .structures import QMatrix

DELIMITERS = {",": "commas", ";": "semicolons", "\t": "tabs"}
#: headings that say a column names the students (lower case)
LABEL_HEADINGS = {
    "", "id", "name", "code", "student", "student id", "student_id", "respondent", "participant", "no", "no.", "#",
    "ime", "ime i prezime", "prezime", "šifra", "sifra", "učenik", "ucenik", "ispitanik", "indeks", "redni broj", "rb", "r.br.",
}


@dataclass(frozen=True)
class ImportedResponses:
    dataset: ResponseDataset
    content: bytes                                     # the plain CSV; the dataset's hash is its hash
    labels: list[str] = field(default_factory=list)    # one per row, or empty
    label_heading: str = ""
    notes: list[str] = field(default_factory=list)     # what was done to the file, for the person who uploaded it


def import_responses(data: bytes, source_name: str | None = None) -> ImportedResponses:
    """Responses from a CSV (commas, semicolons or tabs) or an .xlsx file."""
    rows, notes = _rows(data)
    if len(rows) < 2:
        raise DatasetError("The file needs a header row with the item ids and at least one response row.")

    header = [cell for cell in rows[0][1]]
    if all(cell in ("0", "1") for cell in header):
        raise DatasetError("The first row must hold the item ids (e.g. a, b, c), but it holds 0 and 1.")
    body = rows[1:]
    for line, row in body:
        if len(row) != len(header):
            raise DatasetError(f"Line {line}: expected {len(header)} values, got {len(row)}.")

    labels, heading = [], ""
    if _names_students(header[0], [row[0] for _, row in body], len(header)):
        labels, heading = [row[0] for _, row in body], header[0]
        header, body = header[1:], [(line, row[1:]) for line, row in body]
        notes.append(f"The first column{f' ({heading})' if heading else ''} is kept as student labels. Only you see "
                     "them: they are not part of the data that analyses and other services get.")
    _check(header, body)

    if not notes:                                       # already plain: the person's own bytes
        try:
            return ImportedResponses(ResponseDataset.from_csv_bytes(data, source_name), data)
        except DatasetError:
            notes.append("Empty columns at the end were left out.")
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(row for _, row in body)
    content = out.getvalue().encode("utf-8")
    return ImportedResponses(ResponseDataset.from_csv_bytes(content, source_name), content, labels, heading, notes)


#: headings of the first column that say the rows are items, so the file is a Q-matrix
ITEM_HEADINGS = {"item", "items", "zadatak", "zadaci", "stavka"}


def is_q_matrix(data: bytes) -> bool:
    """Whether a table is a Q-matrix (its first column is headed "item") rather than responses."""
    try:
        rows, _ = _rows(data)
    except DatasetError:
        return False
    return bool(rows) and rows[0][1][0].lower() in ITEM_HEADINGS


def import_q_matrix(data: bytes) -> tuple[QMatrix, bytes, list[str]]:
    """A Q-matrix from a table: a header with the competencies, then per item its id and 0 or 1
    per competency. Returns it with the plain CSV that holds it and notes on how it was read."""
    rows, notes = _rows(data)
    if len(rows) < 2 or len(rows[0][1]) < 2:
        raise DatasetError("A Q-matrix needs a header row with the competencies and one row per item.")
    header = rows[0][1]
    for line, row in rows[1:]:
        if len(row) != len(header):
            raise DatasetError(f"Line {line}: expected {len(header)} values, got {len(row)}.")
        for competency, value in zip(header[1:], row[1:]):
            if value not in ("0", "1"):
                what = "the cell is empty or unknown" if value.upper() in ("", "NA", "?") else f"this is “{value[:30]}”"
                raise DatasetError(f"Line {line}, column {competency}: the value must be 0 or 1, but {what}. An analysis "
                                   "needs every cell of the Q-matrix.")
    matrix = QMatrix([row[0] for _, row in rows[1:]], header[1:], [[int(v) for v in row[1:]] for _, row in rows[1:]])
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([["item", *matrix.competencies],
                                                    *([i, *row] for i, row in zip(matrix.items, matrix.cells))])
    return matrix, out.getvalue().encode("utf-8"), notes


def _rows(data: bytes) -> tuple[list[tuple[int, list[str]]], list[str]]:
    """The table in a file as (line number, cells), and notes on how it was read."""
    if not data.strip():
        raise DatasetError("The file is empty.")
    notes: list[str] = []
    if data[:4] == b"PK\x03\x04":
        rows = _xlsx_rows(data, notes)
    elif data[:4] == b"\xd0\xcf\x11\xe0":
        raise DatasetError("This is an old Excel file (.xls). Save it as .xlsx or CSV and upload that.")
    else:
        rows = _text_rows(data, notes)
    return _trimmed(rows), notes


def _text_rows(data: bytes, notes: list[str]) -> list[tuple[int, list[str]]]:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data.decode("utf-16", errors="replace")
        notes.append("Read as UTF-16 text.")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1250", errors="replace")       # Excel on Windows in Central Europe
            notes.append("Read with the Windows (Central European) letters.")
    first, _, rest = text.partition("\n")
    skipped = 0
    if first.strip().lower().startswith("sep=") and len(first.strip()) <= 5:     # a line Excel adds
        text, skipped = rest, 1
        notes.append("Excel's first line (sep=) was left out.")

    def parse(delimiter: str) -> list[tuple[int, list[str]]]:
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
        return [(reader.line_num + skipped, [cell.strip() for cell in row]) for row in reader]

    def columns(delimiter: str) -> int:
        return max((len(row) for _, row in parse(delimiter)[:1]), default=0)

    try:
        delimiter = max(DELIMITERS, key=columns)                  # commas win a tie
        if delimiter != ",":
            notes.append(f"The columns were separated by {DELIMITERS[delimiter]}.")
        return parse(delimiter)
    except csv.Error as error:
        raise DatasetError(f"This is not a readable CSV file ({error}).") from error


def _xlsx_rows(data: bytes, notes: list[str]) -> list[tuple[int, list[str]]]:
    try:
        from openpyxl import load_workbook
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError as error:
        raise DatasetError("Excel files need the Python package openpyxl; save the file as CSV instead.") from error
    try:
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheet = book.worksheets[0]
        rows = [(n, [_cell(v) for v in row]) for n, row in enumerate(sheet.iter_rows(values_only=True), start=1)]
    except (InvalidFileException, zipfile.BadZipFile, KeyError, ValueError, IndexError) as error:
        raise DatasetError("This is not a readable Excel file (.xlsx).") from error
    notes.append(f"Read from the Excel sheet “{sheet.title}”"
                 + (", the first of {}.".format(len(book.worksheets)) if len(book.worksheets) > 1 else "."))
    return rows


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _trimmed(rows: list[tuple[int, list[str]]]) -> list[tuple[int, list[str]]]:
    """Without empty rows, and without columns at the end that are empty in every row."""
    rows = [(line, row) for line, row in rows if any(row)]
    width = max((max(i for i, cell in enumerate(row) if cell) + 1 for _, row in rows), default=0)
    return [(line, row[:width] if len(row) > width else row) for line, row in rows]


def _names_students(heading: str, values: list[str], columns: int) -> bool:
    """Whether the first column says who the student is rather than whether an item was solved.

    An item with a mistyped value must not pass for labels, so the heading has to say
    so, or every value has to be different (as codes are) in more than a few rows.
    """
    if columns < 2 or all(value in ("0", "1") for value in values):
        return False
    if heading.lower() in LABEL_HEADINGS:
        return any(values)
    return len(values) > 3 and all(values) and len(set(values)) == len(values)


def _check(header: list[str], body: list[tuple[int, list[str]]]) -> None:
    """Say exactly what is wrong and where, before the strict reader does."""
    for number, item in enumerate(header, start=1):
        if not item:
            raise DatasetError(f"Item column {number} has no item id in the header.")
    repeated = sorted({item for item in header if header.count(item) > 1})
    if repeated:
        raise DatasetError(f"Item ids in the header must be unique; repeated: {', '.join(repeated)}.")
    for line, row in body:
        for item, value in zip(header, row):
            if value in ("0", "1"):
                continue
            if not value:
                raise DatasetError(
                    f"Line {line}, column {item}: the cell is empty. If no answer counts as not solved, write 0; "
                    "otherwise leave that student out.")
            raise DatasetError(
                f"Line {line}, column {item}: values must be 0 or 1, but this is “{value[:30]}”. Keep only the items, "
                "and at most one column that names the students, first.")
