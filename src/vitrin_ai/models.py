from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum


class ActionType(str, Enum):
    SEND_MESSAGE = "send_message"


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
    consumed: bool = False

    def is_valid(self) -> bool:
        if self.approved_at.tzinfo is None:
            raise ValueError("approved_at must be timezone-aware")
        return not self.consumed and self.approved_at <= datetime.now(timezone.utc)
