"""Parameter descriptions, validation before running, and the catalogue."""

import json

import pytest

from ksplatform import (
    CATEGORIES,
    Choice,
    Parameter,
    ParameterError,
    ResponseDataset,
    catalogue,
    get_analysis,
    list_analyses,
    run_analysis,
)
from ksplatform.__main__ import main as cli
from ksplatform.analyses._parameters import resolve
from ksplatform.kinds import KINDS

VERSION = Parameter("version", "integer", "Which algorithm.", default=2, choices=(Choice(1, "one"), Choice(2, "two")))
RATE = Parameter("rate", "number", "A rate.", minimum=0, maximum=1)


def test_defaults_are_filled_in():
    assert resolve((VERSION, RATE), {}) == {"version": 2}
    assert resolve((VERSION, RATE), {"version": 1, "rate": 0.5}) == {"version": 1, "rate": 0.5}


@pytest.mark.parametrize(
    "given, message",
    [
        ({"nope": 1}, "Unknown parameter"),
        ({"version": "2"}, "type integer"),
        ({"version": True}, "type integer"),
        ({"version": 7}, "one of"),
        ({"rate": 1.5}, "at most"),
        ({"rate": -0.1}, "at least"),
    ],
)
def test_invalid_parameters_are_rejected(given, message):
    with pytest.raises(ParameterError, match=message):
        resolve((VERSION, RATE), given)


def test_required_parameter():
    required = Parameter("k", "integer", "Needed.", required=True)
    with pytest.raises(ParameterError, match="required"):
        resolve((required,), {})


def test_a_default_outside_the_choices_is_a_definition_error():
    with pytest.raises(ParameterError):
        Parameter("version", "integer", "x", default=5, choices=(Choice(1, "one"),))


def test_invalid_parameters_never_reach_the_tool():
    # No R needed: the check happens before the tool is called.
    dataset = ResponseDataset.from_csv_bytes(b"a,b\n1,0\n1,1\n")
    with pytest.raises(ParameterError, match="one of"):
        run_analysis("daks.iita", {"responses": dataset}, {"version": 7})
    with pytest.raises(ParameterError, match="Unknown parameter"):
        run_analysis("daks.iita", {"responses": dataset}, {"versoin": 1})


@pytest.mark.parametrize("analysis", list_analyses(), ids=lambda a: a.id)
def test_every_analysis_is_fully_described(analysis):
    description = analysis.describe()
    json.dumps(description)  # serialisable for an interface or an MCP server
    assert description["description"]
    assert all(KINDS[i["kind"]] == i["description"] for i in description["inputs"])
    assert description["output"]["description"] == KINDS[analysis.output_kind]
    for parameter in description["parameters"]:
        assert parameter["description"]
        if parameter["choices"]:
            assert all(choice["label"] for choice in parameter["choices"])

    schema = analysis.parameters_schema()
    assert schema["type"] == "object" and schema["additionalProperties"] is False
    assert set(schema["properties"]) == {p.name for p in analysis.parameters}


def test_schema_lists_allowed_values():
    schema = get_analysis("daks.iita").parameters_schema()["properties"]["version"]
    assert schema["enum"] == [1, 2, 3] and schema["default"] == 2
    assert "2 = corrected IITA" in schema["description"]


def test_catalogue_groups_every_analysis_by_step():
    groups = catalogue()
    assert [g["category"] for g in groups] == [c for c in CATEGORIES if list_analyses(c)]
    listed = [a["id"] for g in groups for a in g["analyses"]]
    assert sorted(listed) == sorted(a.id for a in list_analyses())
    assessment = next(g for g in groups if g["category"] == "assessment")
    assert {a["package"] for a in assessment["analyses"]} == {"CDM", "kst", "pks"}


def test_command_line_catalogue(capsys):
    cli(["catalogue", "--json"])
    assert json.loads(capsys.readouterr().out) == catalogue()
    cli(["catalogue"])
    text = capsys.readouterr().out
    assert "daks.iita" in text and "2: corrected IITA" in text
