"""The release workflow publishes from a tag, so the two version strings must agree."""

import re
from pathlib import Path

import ekagra

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def _pyproject_version() -> str:
    # tomllib is 3.11+, and the toolkit supports 3.10, so read the [project] version with a regex.
    text = PYPROJECT.read_text(encoding="utf-8")
    project = re.search(r"^\[project\]\s*$(.*?)(?=^\[|\Z)", text, re.M | re.S)
    assert project, "no [project] table in pyproject.toml"
    match = re.search(r'^version\s*=\s*"([^"]+)"', project.group(1), re.M)
    assert match, "no version in [project]"
    return match.group(1)


def test_module_version_matches_pyproject():
    assert ekagra.__version__ == _pyproject_version()


def test_version_is_pep440_release():
    assert re.fullmatch(r"\d+\.\d+\.\d+((a|b|rc)\d+)?", ekagra.__version__)
