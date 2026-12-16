"""Release consistency: one version everywhere, and a fully pinned requirements.txt."""

from __future__ import annotations

import re
from pathlib import Path

from agriflight import __version__
from agriflight.services import project_status

REPO = Path(__file__).resolve().parents[1]


def test_version_is_the_same_in_package_metadata_and_status_text():
    # regex rather than tomllib, which needs Python 3.11 (the package supports 3.10)
    found = re.findall(r'^version\s*=\s*"([^"]+)"', (REPO / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    assert found == [__version__]
    assert f"v{__version__}" in project_status.MILESTONE


def test_requirements_are_pinned_and_exclude_the_project_itself():
    lines = [ln.strip() for ln in (REPO / "requirements.txt").read_text(encoding="utf-8").splitlines()]
    reqs = [ln for ln in lines if ln and not ln.startswith("#")]
    assert reqs, "requirements.txt lists no packages"
    for ln in reqs:
        assert re.fullmatch(r"[A-Za-z0-9_.\-]+==[A-Za-z0-9_.+\-]+", ln), f"not an exact pin: {ln}"
        assert not ln.lower().startswith("agriflight"), "the editable project must not be pinned"
    names = {ln.split("==")[0].lower().replace("_", "-") for ln in reqs}
    for needed in ("pandas", "numpy", "scikit-learn", "ortools", "streamlit", "pytest"):
        assert needed in names
