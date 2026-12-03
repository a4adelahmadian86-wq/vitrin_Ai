from pathlib import Path
import tomllib

import vitrin_ai


def test_runtime_version_matches_project_release_version():
    project_root = Path(__file__).resolve().parents[1]
    with (project_root / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)

    assert vitrin_ai.__version__ == project["project"]["version"]
