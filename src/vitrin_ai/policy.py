from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone

from .models import ActionProposal, Approval


class PolicyDenied(RuntimeError):
    pass


def canonical_payload_hash(proposal: ActionProposal) -> str:
    canonical = json.dumps(
        {
            "action_type": proposal.action_type.value,
            "destination": proposal.destination.strip(),
            "payload": proposal.payload,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class Policy:
    outbound_actions_enabled: bool = False

    def issue_demo_approval(
        self, proposal: ActionProposal, *, owner_confirmed: bool, request_id: str
    ) -> Approval:
        if not owner_confirmed:
            raise PolicyDenied("Owner confirmation is required.")
        return Approval(
            request_id=request_id,
            payload_sha256=canonical_payload_hash(proposal),
            approved_at=datetime.now(timezone.utc),
        )

    def authorize_execution(
        self,
        proposal: ActionProposal,
        approval: Approval | None,
    ) -> None:
        # This release is deliberately simulation-only. A valid approval does not
        # enable Eitaa sending; a separately reviewed transport adapter is required.
        if not self.outbound_actions_enabled:
            raise PolicyDenied("Outbound messages are disabled in this build.")
        if approval is None or not approval.is_valid():
            raise PolicyDenied("A pending message needs explicit owner approval.")
        if approval.payload_sha256 != canonical_payload_hash(proposal):
            raise PolicyDenied("Message or destination changed after approval.")
