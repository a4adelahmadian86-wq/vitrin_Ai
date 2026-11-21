from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum


class ActionType(str, Enum):
    SEND_MESSAGE = "send_message"
    PUBLISH = "publish"
    SUBMIT_ORDER = "submit_order"
    CHANGE_PRICE = "change_price"
    ACCEPT_COMMITMENT = "accept_commitment"


@dataclass(frozen=True)
class ActionProposal:
    action_type: ActionType
    destination: str
    payload: str


@dataclass(frozen=True)
class Approval:
    request_id: str
    payload_sha256: str
    approved_at: datetime
    expires_at: datetime
    consumed: bool = False

    def is_valid_at(self, now: datetime | None = None) -> bool:
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        return not self.consumed and self.approved_at <= now < self.expires_at
