import shutil
from pathlib import Path

import pytest

from src.contracts import Actor
from src.data.build_db import build

SM = Actor(user_id="U-01", role="stage_manager")
PM = Actor(user_id="U-02", role="prop_master")
MG = Actor(user_id="U-03", role="production_manager")


@pytest.fixture(scope="session")
def template_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("tpl") / "template.db"
    build(path, export_csv=False)
    return path


@pytest.fixture()
def db(tmp_path, template_db):
    """A fresh copy of the seeded database for every test, so tests cannot affect each other."""
    path = tmp_path / "test.db"
    shutil.copy(template_db, path)
    return path
