from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


class BackupScheduler:
    """Local, app-open backup scheduler. It never contacts an external service."""

    ENABLED_KEY = "scheduled_backup_enabled"
    INTERVAL_KEY = "scheduled_backup_interval_hours"
    LAST_AT_KEY = "scheduled_backup_last_at"
    LAST_PATH_KEY = "scheduled_backup_last_path"

    def __init__(self, store: Any, backup_dir: Path, default_interval_hours: int = 24):
        self.store = store
        self.backup_dir = Path(backup_dir)
        if not self.store.get_setting(self.ENABLED_KEY):
            self.store.set_setting(self.ENABLED_KEY, "1")
        if not self.store.get_setting(self.INTERVAL_KEY):
            self.store.set_setting(self.INTERVAL_KEY, str(default_interval_hours))

    @property
    def enabled(self) -> bool:
        return self.store.get_setting(self.ENABLED_KEY, "1").strip().lower() in {
            "1", "true", "yes", "on"
        }

    @property
    def interval_hours(self) -> int:
        raw = self.store.get_setting(self.INTERVAL_KEY, "24")
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return 24
        return value if 1 <= value <= 720 else 24

    @property
    def last_backup_at(self) -> str:
        return self.store.get_setting(self.LAST_AT_KEY, "")

    @property
    def last_backup_path(self) -> str:
        return self.store.get_setting(self.LAST_PATH_KEY, "")

    def set_enabled(self, enabled: bool) -> None:
        self.store.set_setting(self.ENABLED_KEY, "1" if enabled else "0")

    def set_interval_hours(self, hours: int) -> None:
        if not isinstance(hours, int) or not 1 <= hours <= 720:
            raise ValueError("فاصله پشتیبان‌گیری باید بین ۱ تا ۷۲۰ ساعت باشد.")
        self.store.set_setting(self.INTERVAL_KEY, str(hours))

    @staticmethod
    def _utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def mark_completed(self, path: Path, now: datetime | None = None) -> None:
        moment = self._utc(now or datetime.now(timezone.utc))
        self.store.set_setting(self.LAST_AT_KEY, moment.isoformat())
        self.store.set_setting(self.LAST_PATH_KEY, str(Path(path).resolve()))

    def run_if_due(self, now: datetime | None = None) -> Path | None:
        if not self.enabled:
            return None
        moment = self._utc(now or datetime.now(timezone.utc))
        previous = self.last_backup_at
        if previous:
            try:
                last = self._utc(datetime.fromisoformat(previous))
            except ValueError:
                last = None
            if last is not None and moment - last < timedelta(hours=self.interval_hours):
                return None
        path = self.store.backup_snapshot(self.backup_dir, keep=20)
        self.mark_completed(path, moment)
        return path
