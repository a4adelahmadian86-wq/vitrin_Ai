from datetime import datetime, timedelta, timezone

import pytest

from vitrin_ai.models import ActionProposal, ActionType, Approval
from vitrin_ai.policy import Policy, PolicyDenied, canonical_payload_hash


def proposal(text="سلام"):
    return ActionProposal(ActionType.SEND_MESSAGE, "eitaa:sample-chat", text)


def test_outbound_disabled_even_with_valid_approval():
    p = proposal()
    now = datetime.now(timezone.utc)
    approval = Approval("req-1", canonical_payload_hash(p), now, now + timedelta(minutes=2))
    with pytest.raises(PolicyDenied, match="disabled"):
        Policy(outbound_actions_enabled=False).authorize_execution(p, approval)


def test_changed_payload_invalidates_approval():
    p = proposal()
    policy = Policy(outbound_actions_enabled=True)
    approval = policy.issue_demo_approval(p, owner_confirmed=True, request_id="req-2")
    with pytest.raises(PolicyDenied, match="changed"):
        policy.authorize_execution(proposal("متن تغییر کرده"), approval)


def test_missing_owner_confirmation_denied():
    with pytest.raises(PolicyDenied, match="Owner confirmation"):
        Policy().issue_demo_approval(proposal(), owner_confirmed=False, request_id="req-3")


def test_expired_approval_denied():
    p = proposal()
    now = datetime.now(timezone.utc)
    approval = Approval("req-4", canonical_payload_hash(p), now - timedelta(minutes=3), now - timedelta(minutes=1))
    with pytest.raises(PolicyDenied, match="current"):
        Policy(outbound_actions_enabled=True).authorize_execution(p, approval, now=now)
