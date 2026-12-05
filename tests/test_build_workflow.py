from pathlib import Path


def test_windows_artifact_upload_is_release_only_and_does_not_block_release():
    workflow = Path(".github/workflows/build-windows.yml").read_text(encoding="utf-8")
    step = workflow.split("      - uses: actions/upload-artifact@v4", 1)[1].split(
        "      - name: Read package version", 1
    )[0]

    assert "github.event_name == 'push'" in step
    assert "github.ref == 'refs/heads/main'" in step
    assert "contains(github.event.head_commit.message, '[release]')" in step
    assert "continue-on-error: true" in step
    assert "retention-days: 7" in step
