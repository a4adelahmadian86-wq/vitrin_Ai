import hashlib

import pytest

from vitrin_ai.mission_executor import GroqMissionExecutor, MissionExecutionError
from vitrin_ai.missions import MissionManager
from vitrin_ai.store import Store
from vitrin_ai.web_handoff import WebAIHandoff, WebAIHandoffError


class NeverCalledProvider:
    def __init__(self):
        self.calls = []

    def is_ready(self):
        return True

    def complete(self, **kwargs):
        self.calls.append(kwargs)
        raise AssertionError("Out-of-scope mission reached the AI provider")


def make_legacy_mission(tmp_path):
    store = Store(tmp_path / "vitrin.sqlite3")
    manager = MissionManager(store)
    mission_id = manager.create(
        scope="channel_content",
        title="مأموریت محتوایی قدیمی",
        brief="محتوای عمومی کانال",
    )
    manager.db.execute(
        "UPDATE mission_runs SET scope='private_messages' WHERE id=?",
        (mission_id,),
    )
    manager.db.commit()
    return store, manager, mission_id


def test_groq_executor_rejects_legacy_non_channel_scope(tmp_path):
    store, manager, mission_id = make_legacy_mission(tmp_path)
    provider = NeverCalledProvider()
    executor = GroqMissionExecutor(manager, provider, tmp_path / "deliveries")
    with pytest.raises(MissionExecutionError, match="خارج از دامنه"):
        executor.build_approval_manifest(mission_id)

    with pytest.raises(MissionExecutionError, match="خارج از دامنه"):
        executor.execute(mission_id, approved_scope_sha256="not-a-valid-consent-hash")

    assert provider.calls == []
    assert manager.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_web_handoff_refuses_to_prepare_legacy_non_channel_scope(tmp_path):
    store, manager, mission_id = make_legacy_mission(tmp_path)
    handoff = WebAIHandoff(store, tmp_path / "deliveries")

    with pytest.raises(WebAIHandoffError, match="خارج از دامنه"):
        handoff.prepare(mission_id)

    assert manager.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_web_handoff_refuses_to_import_response_for_legacy_non_channel_scope(tmp_path):
    store = Store(tmp_path / "vitrin.sqlite3")
    manager = MissionManager(store)
    mission_id = manager.create(
        scope="channel_content",
        title="مأموریت محتوایی",
        brief="محتوای عمومی کانال",
    )
    handoff = WebAIHandoff(store, tmp_path / "deliveries")
    handoff.prepare(mission_id)
    manager.db.execute(
        "UPDATE mission_runs SET scope='private_messages' WHERE id=?",
        (mission_id,),
    )
    manager.db.commit()

    with pytest.raises(WebAIHandoffError, match="خارج از دامنه"):
        handoff.deliver(mission_id, "# پاسخ\n" + ("متن کامل آزمایشی. " * 30))

    assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    store.close()
