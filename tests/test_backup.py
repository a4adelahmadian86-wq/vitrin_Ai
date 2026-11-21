from datetime import datetime, timedelta, timezone

import pytest

from vitrin_ai.backup import BackupScheduler
from vitrin_ai.store import Store


def test_scheduled_backup_runs_on_first_start_and_after_interval(tmp_path):
    store = Store(tmp_path / "vitrin.sqlite3")
    scheduler = BackupScheduler(store, tmp_path / "backups")
    start = datetime(2026, 11, 21, 12, 0, tzinfo=timezone.utc)

    first = scheduler.run_if_due(start)
    assert first is not None and first.is_file()
    assert scheduler.last_backup_path == str(first.resolve())
    assert scheduler.run_if_due(start + timedelta(hours=23)) is None

    second = scheduler.run_if_due(start + timedelta(hours=25))
    assert second is not None and second.is_file()
    assert len(list((tmp_path / "backups").glob("vitrin-*.sqlite3"))) == 2
    store.close()


def test_scheduled_backup_can_be_disabled_and_reenabled(tmp_path):
    store = Store(tmp_path / "vitrin.sqlite3")
    scheduler = BackupScheduler(store, tmp_path / "backups")
    scheduler.set_enabled(False)
    now = datetime(2026, 11, 21, tzinfo=timezone.utc)
    assert scheduler.run_if_due(now) is None
    assert not list((tmp_path / "backups").glob("vitrin-*.sqlite3"))

    scheduler.set_enabled(True)
    assert scheduler.run_if_due(now) is not None
    store.close()


def test_backup_interval_is_validated(tmp_path):
    store = Store(tmp_path / "vitrin.sqlite3")
    scheduler = BackupScheduler(store, tmp_path / "backups")
    scheduler.set_interval_hours(12)
    assert scheduler.interval_hours == 12
    with pytest.raises(ValueError, match="بین ۱ تا ۷۲۰"):
        scheduler.set_interval_hours(0)
    with pytest.raises(ValueError, match="بین ۱ تا ۷۲۰"):
        scheduler.set_interval_hours(721)
    store.close()
