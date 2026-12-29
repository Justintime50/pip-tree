import datetime
import os
import re
import sysconfig
from collections.abc import Iterable
from importlib.metadata import (
    Distribution,
    distributions,
)
from typing import (
    Any,
)

SITE_PACKAGES_PATH = sysconfig.get_paths()["platlib"]

# Matches the distribution name at the start of a requirement (eg: "foo-bar[extra]>=1.0")
_REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)")


def _normalize_name(name: str) -> str:
    """Normalize a distribution name per PEP 503 so names that differ only by case or "-", "_" and "." compare equal."""
    return re.sub(r"[-_.]+", "-", name).lower()


def generate_pip_tree(path: str = SITE_PACKAGES_PATH) -> tuple[list[dict[str, Any]], int]:
    """Generate the Pip Tree of the virtual environment specified."""
    pip_tree_results = []
    required_by_data: dict[str, set[str]] = {}
    package_count = 0

    packages = get_pip_package_list(path)

    for package_count, package in enumerate(packages, start=1):
        package_details = get_package_details(package)
        _generate_reverse_requires_field(required_by_data, package_details)
        pip_tree_results.append(package_details)

    # Append the `required_by` field to each record created from `_generate_reverse_requires_field()`
    for item in pip_tree_results:
        item["required_by"] = sorted(required_by_data.get(_normalize_name(item["name"]), []))

    final_output = sorted(pip_tree_results, key=lambda k: k["name"].lower())

    return final_output, package_count


def get_pip_package_list(path: str = SITE_PACKAGES_PATH) -> Iterable[Distribution]:
    """Get the Pip package list of a Python virtual environment.

    Must be a path like: /project/venv/lib/python3.12/site-packages
    """
    packages = distributions(path=[path])

    return packages


def get_package_details(package: Distribution) -> dict[str, Any]:
    """Build a dictionary of details for a package from Pip."""
    package_location = package._path  # type:ignore
    package_updated_at = (
        datetime.datetime.fromtimestamp(os.path.getctime(package_location)).strftime("%Y-%m-%d")
        if package_location and os.path.exists(package_location)
        else "unknown"
    )

    requires_list = (
        [sorted(str(requirement.replace(" ", "").split(";")[0]) for requirement in package.requires)]
        if package.requires
        else []
    )

    package_details = {
        "name": package.metadata["Name"],
        "version": package.metadata["Version"],
        "updated": package_updated_at,
        "requires": sorted([item for sublist in requires_list for item in set(sublist)]),
    }

    return package_details


def _generate_reverse_requires_field(required_by_data: dict[str, set[str]], package_details: dict[str, Any]):
    """Generate a reversed list from the `requires` fields and create a
    collection of each `required_by` fields so each package can show what it's required by.
    """
    for requirement in package_details["requires"]:
        name_match = _REQUIREMENT_NAME.match(requirement)
        if name_match is not None:
            # Key by the normalized name so Foo_Bar, foo-bar and foo.bar all match the same package
            required_by_data.setdefault(_normalize_name(name_match.group(1)), set()).add(package_details["name"])
