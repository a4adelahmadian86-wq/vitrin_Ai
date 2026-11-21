from pathlib import Path
import runpy


def test_frozen_launcher_imports_package_entrypoint():
    launcher = Path(__file__).parents[1] / "src" / "vitrin_launcher.py"
    namespace = runpy.run_path(str(launcher), run_name="vitrin_launcher_test")
    assert callable(namespace["main"])
