from datetime import datetime, timedelta
import os
import time

import pytest

from vitrin_ai.local_time import local_wall_time_to_aware


def test_local_wall_time_round_trips_in_system_timezone():
    naive = (datetime.now() + timedelta(days=2)).replace(second=0, microsecond=0)
    aware = local_wall_time_to_aware(naive)
    assert aware.replace(tzinfo=None) == naive
    assert aware.utcoffset() is not None


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="time.tzset is unavailable on Windows")
def test_local_wall_time_uses_target_date_dst_offset_and_rejects_transitions():
    previous = os.environ.get("TZ")
    os.environ["TZ"] = "Europe/Berlin"
    time.tzset()
    try:
        winter = local_wall_time_to_aware(datetime(2026, 1, 15, 12, 0))
        summer = local_wall_time_to_aware(datetime(2026, 7, 15, 12, 0))
        assert winter.utcoffset() == timedelta(hours=1)
        assert summer.utcoffset() == timedelta(hours=2)

        with pytest.raises(ValueError, match="وجود ندارد"):
            local_wall_time_to_aware(datetime(2026, 3, 29, 2, 30))
        with pytest.raises(ValueError, match="دو بار رخ می‌دهد"):
            local_wall_time_to_aware(datetime(2026, 10, 25, 2, 30))
    finally:
        if previous is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous
        time.tzset()


def test_local_wall_time_rejects_already_aware_input():
    with pytest.raises(ValueError, match="naive"):
        local_wall_time_to_aware(datetime.now().astimezone())
