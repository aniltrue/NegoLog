import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(path: str) -> str:
    with open(os.path.join(ROOT, path), "r", encoding="utf-8") as f:
        return f.read()


def package_version() -> str:
    return re.search(r'^version = "(.+)"', read("pyproject.toml"), re.MULTILINE).group(1)


def test_changelog_starts_with_the_package_version():
    latest = re.search(r"^## \[(.+?)]", read("CHANGELOG.md"), re.MULTILINE).group(1)

    assert latest == package_version()


def test_citation_and_readme_have_the_package_version():
    version = package_version()

    assert re.search(r"^version: (.+)$", read("CITATION.cff"), re.MULTILINE).group(1) == version
    assert f"version-{version}-" in read("README.md")


def test_released_version_has_the_same_date_in_the_changelog_and_the_citation():
    changelog = re.search(r"^## \[.+?] - (.+)$", read("CHANGELOG.md"), re.MULTILINE).group(1)

    if changelog == "Unreleased":
        pytest.skip("The latest version is not released yet.")

    assert re.search(r"^date-released: (.+)$", read("CITATION.cff"), re.MULTILINE).group(1) == changelog


@pytest.mark.parametrize("path", ["frontend/package.json", "frontend/package-lock.json"])
def test_web_ui_has_the_package_version(path: str):
    if not os.path.exists(os.path.join(ROOT, path)):
        pytest.skip("The Web UI source is not downloaded.")

    assert json.loads(read(path))["version"] == package_version()


def test_documentation_has_the_package_version():
    if not os.path.exists(os.path.join(ROOT, "docs_src", "conf.py")):
        pytest.skip("The documentation source is not downloaded.")

    assert re.search(r'^release = "(.+)"', read("docs_src/conf.py"), re.MULTILINE).group(1) == package_version()
