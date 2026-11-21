import os

import pytest


@pytest.mark.skipif(os.name != "nt", reason="Windows desktop import smoke test")
def test_desktop_module_imports_on_windows():
    from vitrin_ai import desktop
    assert callable(desktop.main)
    assert hasattr(desktop, "VitrinApp")
