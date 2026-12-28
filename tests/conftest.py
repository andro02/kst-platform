import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from ksplatform import KnowledgeStructure, PrerequisiteRelation, ResponseDataset

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "data"

#: In Docker the tools are containers (KST_TOOLS); elsewhere they run here, if their packages are installed.
IN_CONTAINERS = "://" in os.environ.get("KST_TOOLS", "")


def r_package_version(package: str) -> tuple[int, ...]:
    """Installed version of an R package, e.g. (0, 8, 0); () if it or R is missing."""
    if shutil.which("Rscript") is None:
        return ()
    out = subprocess.run(
        ["Rscript", "-e", f'cat(as.character(packageVersion("{package}")))'], capture_output=True, text=True
    ).stdout
    return tuple(int(part) for part in out.replace("-", ".").split(".") if part)


#: R on this computer, for tests that start a tool written in R themselves
requires_local_r = pytest.mark.skipif(shutil.which("Rscript") is None, reason="Rscript is not installed")

requires_r = pytest.mark.skipif(not IN_CONTAINERS and shutil.which("Rscript") is None,
                                reason="needs the tools in containers, or Rscript")

requires_learning_spaces = pytest.mark.skipif(
    not IN_CONTAINERS and importlib.util.find_spec("learning_spaces") is None, reason="learning_spaces is not installed"
)

requires_pks_predict = pytest.mark.skipif(
    not IN_CONTAINERS and r_package_version("pks") < (0, 7), reason="pks.assess needs pks >= 0.7-0 (predict.blim)"
)

requires_cdm = pytest.mark.skipif(not IN_CONTAINERS and not r_package_version("CDM"), reason="needs the R package CDM")


@pytest.fixture(scope="session")
def chain_dataset():
    # Simulated data: a is a prerequisite of b, b of c; d is independent.
    return ResponseDataset.from_csv_file(EXAMPLES / "chain_example.csv")


def chain_states(order):
    """States of a chain over `order` (first item easiest) with an independent d."""
    rows = []
    for length in range(len(order) + 1):
        for d in (0, 1):
            solved = set(order[:length]) | ({"d"} if d else set())
            rows.append([int(item in solved) for item in ["a", "b", "c", "d"]])
    return rows


@pytest.fixture(scope="session")
def true_structure():
    """The structure the example data was simulated from: a -> b -> c, d independent."""
    return KnowledgeStructure(["a", "b", "c", "d"], chain_states(["a", "b", "c"]))


@pytest.fixture(scope="session")
def reversed_structure():
    """A deliberately wrong structure: c -> b -> a."""
    return KnowledgeStructure(["a", "b", "c", "d"], chain_states(["c", "b", "a"]))


@pytest.fixture(scope="session")
def chain_relation():
    return PrerequisiteRelation(["a", "b", "c", "d"], [("a", "b"), ("b", "c")])


# --- web: every request comes from a signed-in person ------------------------------------

PASSWORD = "learning-spaces-2026"


@pytest.fixture
def user(django_user_model):
    return django_user_model.objects.create_user("ana", password=PASSWORD)


@pytest.fixture
def other_user(django_user_model):
    return django_user_model.objects.create_user("boris", password=PASSWORD)


@pytest.fixture
def anonymous_client():
    from django.test import Client

    return Client()


@pytest.fixture
def client(user):
    """pytest-django's client, signed in as `user` (pages and the API need a person)."""
    from django.test import Client

    signed_in = Client()
    signed_in.force_login(user)
    return signed_in
