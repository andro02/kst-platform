"""Reading the files people have: other separators, Excel, a column of student codes."""

import hashlib
import io
from pathlib import Path

import pytest

from ksplatform import DatasetError, import_responses

PLAIN = b"a,b\n1,0\n1,1\n"
PISA = Path(__file__).resolve().parents[1] / "examples" / "data" / "pisa.csv"


def xlsx(*rows, sheets=1) -> bytes:
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    book.active.title = "Test"
    for row in rows:
        book.active.append(row)
    for _ in range(sheets - 1):
        book.create_sheet()
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


@pytest.mark.parametrize("data", [PLAIN, b"a,b\r\n1,0\r\n1,1\r\n", b"\xef\xbb\xbfa,b\n1,0\n", PISA.read_bytes()])
def test_a_plain_file_is_kept_byte_for_byte(data):
    found = import_responses(data)
    assert found.content == data and found.notes == [] and found.labels == []
    assert found.dataset.content_hash == hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("data, note", [
    (b"a;b\r\n1;0\r\n1;1\r\n", "semicolons"),
    (b"a\tb\n1\t0\n1\t1\n", "tabs"),
    (b"sep=;\na;b\n1;0\n1;1\n", "sep="),
    ("a\tb\r\n1\t0\r\n1\t1\r\n".encode("utf-16"), "UTF-16"),
    (b"a,b,\n1,0,\n1,1,\n", "Empty columns"),
])
def test_other_text_files_become_the_same_plain_file(data, note):
    found = import_responses(data)
    assert found.content == PLAIN and any(note in n for n in found.notes)
    assert found.dataset.content_hash == hashlib.sha256(PLAIN).hexdigest()


def test_the_same_responses_have_the_same_hash_whatever_the_file():
    semicolons = PISA.read_bytes().replace(b",", b";")
    assert import_responses(semicolons).dataset.content_hash == import_responses(PISA.read_bytes()).dataset.content_hash


def test_excel():
    found = import_responses(xlsx(["a", "b", None], [1, 0.0, None], [True, 1, None], [None, None, None], sheets=2))
    assert found.content == PLAIN
    assert "the first of 2" in found.notes[0]
    with pytest.raises(DatasetError, match="old Excel"):
        import_responses(b"\xd0\xcf\x11\xe0" + b"0" * 50)
    with pytest.raises(DatasetError, match="not a readable Excel"):
        import_responses(b"PK\x03\x04broken")


@pytest.mark.parametrize("data, labels, heading", [
    ("šifra;a;b\nM-014;1;0\nM-015;1;1\n".encode(), ["M-014", "M-015"], "šifra"),
    ("Ime,a,b\nAna,1,0\nAna,1,1\n".encode(), ["Ana", "Ana"], "Ime"),              # two students, one name
    ("učenik;a;b\nĐorđe;1;0\nŽeljka;1;1\n".encode("cp1250"), ["Đorđe", "Željka"], "učenik"),
    (b",a,b\n1,1,0\n2,1,1\n", ["1", "2"], ""),                                      # numbered rows
])
def test_student_labels_are_taken_out_of_the_data(data, labels, heading):
    found = import_responses(data)
    assert found.labels == labels and found.label_heading == heading
    assert found.content == PLAIN and found.dataset.items == ["a", "b"]
    assert "Only you see them" in found.notes[-1]


def test_different_codes_are_labels_whatever_the_heading():
    found = import_responses(b"kod uzorka,a\nx1,1\nx2,0\nx3,1\nx4,0\n")
    assert found.labels == ["x1", "x2", "x3", "x4"]


@pytest.mark.parametrize("data, message", [
    (b"a,b\n1,0\n1,2\n", "Line 3, column b: values must be 0 or 1, but this is “2”"),
    (b"a,b\n2,0\n1,1\n1,0\n0,0\n", "Line 2, column a"),                              # a mistake, not a label
    (b"a,b\n1,\n1,1\n", "Line 2, column b: the cell is empty"),
    (b"ime,razred,a\nAna,3a,1\nIva,3b,0\n", "column razred"),
    (b"1,0\n1,1\n", "first row must hold the item ids"),
    (b"a,b\n1,0,1\n", "expected 2 values, got 3"),
    (b"a,b\n", "at least one response row"),
    (b"a,a\n1,0\n", "unique; repeated: a"),
    (b"a,,c\n1,0,1\n", "Item column 2"),
    (b"  \n", "empty"),
])
def test_what_is_wrong_is_said_with_its_place(data, message):
    with pytest.raises(DatasetError, match=message):
        import_responses(data)


def test_repeated_steps():
    from ksplatform.pipelines import repeated_steps

    def step(id, analysis="daks.iita", inputs=None, **params):
        return {"id": id, "analysis": analysis, "inputs": inputs or {"responses": "data.responses"}, "params": params}

    assert repeated_steps({"steps": [step("x", version=1), step("y", version=2)]}) == []
    assert repeated_steps({"steps": [step("x"), step("y", "learning_spaces.iita")]}) == []
    [one] = repeated_steps({"steps": [step("x"), step("y", version=2)]})              # 2 is the default
    assert one.startswith("Steps 1 and 2 are the same: daks.iita")
    built = [step("x"), step("y"), step("s", "kst.space", {"relation": "x"}), step("t", "kst.space", {"relation": "y"})]
    assert [w[:17] for w in repeated_steps({"steps": built})] == ["Steps 1 and 2 are", "Steps 3 and 4 are"]
