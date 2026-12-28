"""The CDM tool (tools/cdm): DINA and DINO, with the Q-matrix and the pages that show the result.

In Docker the tool is its own container (KST_TEST_CDM); elsewhere it runs here if R has CDM.
"""

import csv
import io
import os
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from ksplatform import AnalysisError, QMatrix, ResponseDataset, import_q_matrix, is_q_matrix, run_analysis
from ksplatform.analyses import _tools

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "examples" / "data"


def _r_has_cdm() -> bool:
    return bool(shutil.which("Rscript")) and subprocess.run(
        ["Rscript", "-e", "library(CDM)"], capture_output=True).returncode == 0


@pytest.fixture(scope="module")
def cdm(tmp_path_factory):
    from test_tools import start

    process, url = None, os.environ.get("KST_TEST_CDM")
    if not url:
        if not _r_has_cdm():
            pytest.skip("needs the CDM tool: KST_TEST_CDM or the R package CDM")
        folder = tmp_path_factory.mktemp("cdm")
        for file in ("tools/serve.py", "r/common.R", "tools/cdm/tool.json", "tools/cdm/din.R"):
            shutil.copy(ROOT / file, folder)
        process, url = start(folder)
    before = os.environ.get("KST_TOOLS")
    os.environ["KST_TOOLS"] = url
    _tools.forget()
    yield url
    os.environ.pop("KST_TOOLS")
    if before is not None:
        os.environ["KST_TOOLS"] = before
    _tools.forget()
    if process:
        process.kill()


Q = QMatrix(["i1", "i2", "i3", "i4", "i5", "i6"], ["add", "reduce"], [[1, 0], [1, 0], [0, 1], [0, 1], [1, 1], [1, 1]])


def simulated(n=400, seed=1):
    """Respondents with known skills; one answer in ten is a slip or a guess."""
    rng = random.Random(seed)
    skills = [[rng.randint(0, 1), rng.randint(0, 1)] for _ in range(n)]
    rows = [[int(all(s >= q for s, q in zip(who, needs))) ^ (rng.random() < 0.1) for needs in Q.cells] for who in skills]
    text = ",".join(Q.items) + "\n" + "".join(",".join(map(str, map(int, r))) + "\n" for r in rows)
    return skills, ResponseDataset.from_csv_bytes(text.encode())


def test_dina_finds_the_skills_that_made_the_responses(cdm):
    skills, responses = simulated()
    run = run_analysis("cdm.din", {"responses": responses, "q_matrix": Q})
    found = [r["mastered"] for r in run.result["respondents"]]
    right = sum(a == b for x, y in zip(skills, found) for a, b in zip(x, y)) / (2 * len(skills))
    assert right > 0.9 and run.result["converged"] is True
    assert 0.4 < run.result["prevalence"]["add"] < 0.6
    assert all(0 <= run.result[k][i] < 0.25 for k in ("guess", "slip") for i in Q.items)
    assert run.params == {"rule": "DINA"} and "CDM" in run.environment["packages"]


def test_the_order_of_the_q_matrix_does_not_matter(cdm):
    _, responses = simulated()
    turned = QMatrix(Q.items[::-1], Q.competencies, Q.cells[::-1])
    assert turned.content_hash == Q.content_hash
    first, second = (run_analysis("cdm.din", {"responses": responses, "q_matrix": q}).result for q in (Q, turned))
    assert first["respondents"] == second["respondents"]


def test_the_published_fraction_subtraction_data(cdm):
    """The same numbers as CDM::din gives directly on its own copy of the data."""
    responses = ResponseDataset.from_csv_file(DATA / "fraction_subtraction.csv")
    q, _, _ = import_q_matrix((DATA / "fraction_subtraction_q.csv").read_bytes())
    assert (responses.n_respondents, len(q.items), len(q.competencies)) == (536, 20, 8)
    result = run_analysis("cdm.din", {"responses": responses, "q_matrix": q}).result
    assert result["log_likelihood"] == pytest.approx(-4402.35, abs=0.5)
    assert result["prevalence"]["S1"] == pytest.approx(0.58, abs=0.01)


@pytest.mark.parametrize("q, message", [
    (QMatrix(["i1", "x"], ["add"], [[1], [1]]), "Only in the responses: i2.*Only in the Q-matrix: x"),
    (QMatrix(Q.items, ["add"], [[0], [1], [1], [1], [1], [1]]), "require no competency in the Q-matrix: i1"),
    (QMatrix(Q.items, ["add", "none"], [[1, 0]] * 6), "nothing can be said about them: none"),
])
def test_a_q_matrix_that_cannot_work_is_explained(cdm, q, message):
    _, responses = simulated(50)
    with pytest.raises(AnalysisError, match=message):
        run_analysis("cdm.din", {"responses": responses, "q_matrix": q})


# --- the Q-matrix as a file -----------------------------------------------------------------


def test_a_q_matrix_is_told_from_responses_by_its_first_heading():
    assert is_q_matrix(b"item,A1,A2\ni1,1,0\n") and is_q_matrix(b"Zadatak;A1\ni1;1\n")
    assert not is_q_matrix(b"a,b\n1,0\n") and not is_q_matrix("šifra,a\nM1,1\n".encode()) and not is_q_matrix(b"")
    matrix, content, notes = import_q_matrix(b"Item;A1;A2\r\ni1;1;0\r\ni2;0;1\r\n")
    assert content == b"item,A1,A2\ni1,1,0\ni2,0,1\n" and "semicolons" in notes[0]
    assert matrix.cells == [[1, 0], [0, 1]]
    with pytest.raises(ValueError, match="Line 2, column A2.*empty or unknown.*needs every cell"):
        import_q_matrix(b"item,A1,A2\ni1,1,NA\n")
    with pytest.raises(ValueError, match="Item ids must be unique"):
        import_q_matrix(b"item,A1\ni1,1\ni1,1\n")


@pytest.mark.django_db
def test_from_upload_to_every_students_skills(cdm, client, user):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from runs.models import Dataset

    _, responses = simulated(60)
    text = "šifra," + ",".join(Q.items) + "\n" + "".join(f"M-{n:02d},{','.join(map(str, row))}\n" for n, row in enumerate(responses.responses))
    q_text = "item,add,reduce\n" + "".join(f"{i},{a},{b}\n" for i, (a, b) in zip(Q.items, Q.cells))
    client.post("/data", {"file": SimpleUploadedFile("class.csv", text.encode())})
    page = client.post("/data", {"file": SimpleUploadedFile("q.csv", q_text.encode())}, follow=True).content.decode()
    assert "2 competencies, 6 items" in page and "solving the item requires the competency" in page

    data = {d.kind: str(d.pk) for d in Dataset.objects.filter(owner=user)}
    options = client.post("/api/pipelines/options", {"steps": [], "data": {"responses": data["responses"], "q_matrix": data["q_matrix"]}},
                          content_type="application/json").json()["options"]
    assert "cdm.din" in [o["analysis"] for o in options]
    spec = {"steps": [{"id": "skills", "analysis": "cdm.din", "inputs": {"responses": "data.responses", "q_matrix": "data.q_matrix"}}]}
    run = client.post("/api/runs", {"spec": spec, "data": {"responses": data["responses"], "q_matrix": data["q_matrix"]}},
                      content_type="application/json").json()
    assert run["status"] == "succeeded", run
    shown = client.get(f"/runs/{run['id']}").content.decode()
    assert "Students who mastered each competency" in shown and "M-07" in shown and 'class="skill-yes"' in shown
    rows = list(csv.DictReader(io.StringIO(client.get(f"/runs/{run['id']}/steps/skills/students.csv").content.decode("utf-8-sig"))))
    assert len(rows) == 60 and rows[7]["student"] == "M-07" and 0 <= float(rows[7]["add"]) <= 1
