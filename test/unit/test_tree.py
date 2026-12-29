import locale
import re
from pathlib import Path

import pytest

import pip_tree


def _write_distribution(site_packages: Path, name: str, version: str, requires: list[str] | None = None) -> None:
    dist_info = site_packages / f"{name}-{version}.dist-info"
    dist_info.mkdir()
    metadata = f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
    metadata += "".join(f"Requires-Dist: {requirement}\n" for requirement in requires or [])
    (dist_info / "METADATA").write_text(metadata)


def test_get_package_details():
    """The poor man's approach to unit testing this library is to feed
    its own virtual environment details to itself and assert they match.

    Asserting the entire collection is difficult due to odd environment
    dependencies (such as pip itself being a different version in build systems),
    so we simply assert that certain attributes exist for a package such as `pytest`.
    """
    package_details, package_count = pip_tree.generate_pip_tree()

    assert any(item["name"] == "pytest" for item in package_details)
    assert any([] == item["requires"] for item in package_details)
    assert any("pytest" in item["required_by"] for item in package_details)
    assert 15 < package_count < 30  # Assert the package count is within a reasonable number for this package


def test_required_by_matches_normalized_package_names(tmp_path):
    """required_by matches requirements to packages regardless of case or "-", "_" and "." separators."""
    _write_distribution(
        tmp_path,
        "user",
        "1.0",
        ["hyphen-pkg>=1.0", "hyphen-pkg[extra]>=1.0", "foo-bar>=2", "dotted-name", "paren-pkg(>=1.0)"],
    )
    _write_distribution(tmp_path, "hyphen-pkg", "1.0")
    _write_distribution(tmp_path, "Foo_Bar", "1.0")
    _write_distribution(tmp_path, "dotted.name", "1.0")
    _write_distribution(tmp_path, "paren-pkg", "1.0")
    # A malformed requirement without a distribution name is ignored
    _write_distribution(tmp_path, "malformed", "1.0", [">=1.0"])

    package_details, package_count = pip_tree.generate_pip_tree(str(tmp_path))
    required_by = {item["name"]: item["required_by"] for item in package_details}

    assert package_count == 6
    assert required_by == {
        "user": [],
        "hyphen-pkg": ["user"],
        "Foo_Bar": ["user"],
        "dotted.name": ["user"],
        "paren-pkg": ["user"],
        "malformed": [],
    }


def test_updated_date_is_locale_independent(tmp_path):
    """The updated date is formatted even when the time locale is not English."""
    try:
        locale.setlocale(locale.LC_TIME, "fr_FR.UTF-8")
    except locale.Error:
        pytest.skip("fr_FR.UTF-8 locale is not available")

    try:
        _write_distribution(tmp_path, "localized", "1.0")

        package_details, _ = pip_tree.generate_pip_tree(str(tmp_path))

        assert package_details[0]["updated"] != "unknown"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", package_details[0]["updated"])
    finally:
        locale.setlocale(locale.LC_TIME, "C")
