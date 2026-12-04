"""Local wall-clock conversion that respects the operating system's DST rules."""

from __future__ import annotations

import time
from datetime import datetime


def local_wall_time_to_aware(value: datetime) -> datetime:
    """Convert a naive local wall time to an aware datetime using OS timezone rules.

    Reject nonexistent spring-forward times and ambiguous fall-back times rather
    than silently scheduling a post at an unintended instant.
    """
    if value.tzinfo is not None:
        raise ValueError("Expected a naive local wall-clock datetime.")

    fields = (value.year, value.month, value.day, value.hour, value.minute, value.second)
    candidates: dict[float, float] = {}
    for is_dst in (0, 1):
        local_tuple = (*fields, -1, -1, is_dst)
        try:
            timestamp = time.mktime(local_tuple)
            round_trip = time.localtime(timestamp)
        except (OverflowError, OSError, ValueError) as exc:
            raise ValueError("Local date/time is outside the supported system range.") from exc
        if round_trip[:6] == fields:
            candidates[round(timestamp, 6)] = timestamp

    if not candidates:
        raise ValueError(
            "این ساعت به‌دلیل تغییر ساعت رسمی در منطقه زمانی رایانه وجود ندارد؛ زمان دیگری انتخاب کن."
        )
    if len(candidates) > 1:
        raise ValueError(
            "این ساعت به‌دلیل تغییر ساعت رسمی دو بار رخ می‌دهد؛ برای جلوگیری از زمان‌بندی مبهم، ساعت دیگری انتخاب کن."
        )

    timestamp = next(iter(candidates.values()))
    return datetime.fromtimestamp(timestamp).astimezone()
