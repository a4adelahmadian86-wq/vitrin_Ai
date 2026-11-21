from datetime import datetime, timezone

import pytest

from vitrin_ai.models import ActionProposal, ActionType, Approval
from vitrin_ai.policy import Policy, PolicyDenied, canonical_payload_hash


def proposal(text="سلام", destination="eitaa:sample-chat"):
    return ActionProposal(ActionType.SEND_MESSAGE, destination, text)


def test_outbound_disabled_even_with_valid_approval():
    p = proposal()
    approval = Approval("req-1", canonical_payload_hash(p), datetime.now(timezone.utc))
    with pytest.raises(PolicyDenied, match="disabled"):
        Policy(outbound_actions_enabled=False).authorize_execution(p, approval)


def test_changed_payload_invalidates_approval():
    p = proposal()
    approval = Policy().issue_demo_approval(p, owner_confirmed=True, request_id="req-2")
    with pytest.raises(PolicyDenied, match="changed"):
        Policy(outbound_actions_enabled=True).authorize_execution(
            proposal("متن تغییر کرده"), approval
        )


def test_changed_destination_invalidates_approval():
    p = proposal()
    approval = Policy().issue_demo_approval(p, owner_confirmed=True, request_id="req-3")
    with pytest.raises(PolicyDenied, match="changed"):
        Policy(outbound_actions_enabled=True).authorize_execution(
            proposal(destination="eitaa:another-chat"), approval
        )


def test_missing_owner_confirmation_denied():
    with pytest.raises(PolicyDenied, match="Owner confirmation"):
        Policy().issue_demo_approval(proposal(), owner_confirmed=False, request_id="req-4")


def test_pending_approval_does_not_expire_automatically():
    p = proposal()
    approval = Approval("req-5", canonical_payload_hash(p), datetime(2020, 1, 1, tzinfo=timezone.utc))
    assert approval.is_valid()


def test_consumed_approval_cannot_be_reused():
    p = proposal()
    approval = Approval(
        "req-6", canonical_payload_hash(p), datetime.now(timezone.utc), consumed=True
    )
    with pytest.raises(PolicyDenied, match="explicit owner approval"):
        Policy(outbound_actions_enabled=True).authorize_execution(p, approval)
