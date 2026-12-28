from pathlib import Path

import pytest

from ksplatform import (
    CATEGORIES,
    PrerequisiteRelation,
    ResponseDataset,
    get_analysis,
    list_analyses,
    run_analysis,
    tool_problems,
)
from ksplatform.analyses._tools import folders

ROOT = Path(__file__).resolve().parents[1]


def test_every_package_is_found_and_none_has_problems():
    ids = {analysis.id for analysis in list_analyses()}
    assert ids == {"cdm.din", "daks.iita", "daks.relation", "daks.space", "kst.assess", "kst.relation", "kst.space",
                   "kst.validate", "learning_spaces.iita", "learning_spaces.space", "pks.assess", "pks.blim", "pks.ita"}
    assert tool_problems() == []


def test_the_same_question_is_asked_the_same_way_in_every_package():
    # each package describes its own parameters, so nothing but this keeps them equal
    parameters = lambda id: get_analysis(id).parameters  # noqa: E731
    assert parameters("daks.iita") == parameters("learning_spaces.iita")
    assert parameters("pks.blim") == parameters("pks.assess")


def test_every_tool_is_a_service_that_the_platform_asks():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    for folder in map(Path, folders()):
        service = folder.name.replace("_", "-")
        assert f"dockerfile: tools/{folder.name}/Dockerfile" in compose
        assert f"http://{service}:9000" in compose and f"  {service}: " in compose
        assert "COPY tools/serve.py" in (folder / "Dockerfile").read_text(encoding="utf-8")


def test_every_analysis_has_a_known_category():
    assert all(analysis.category in CATEGORIES for analysis in list_analyses())


def test_list_by_category():
    assert {analysis.id for analysis in list_analyses("data_fit")} == {"kst.validate", "pks.blim"}
    assert {analysis.id for analysis in list_analyses("assessment")} == {"cdm.din", "kst.assess", "pks.assess"}


def test_unknown_analysis():
    with pytest.raises(ValueError, match="Unknown analysis"):
        get_analysis("nope.nothing")


def test_wrong_input_kind_is_rejected_before_running():
    relation = PrerequisiteRelation(items=["a", "b"])
    with pytest.raises(ValueError, match="must be of kind 'responses'"):
        run_analysis("daks.iita", {"responses": relation})


def test_missing_input_is_rejected():
    dataset = ResponseDataset.from_csv_bytes(b"a,b\n1,0\n")
    with pytest.raises(ValueError, match="expects inputs"):
        run_analysis("kst.space", {"responses": dataset})
