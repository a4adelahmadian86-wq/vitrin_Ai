from __future__ import annotations

import argparse
import json
import uuid
from dataclasses import asdict
from datetime import datetime, timezone

from .models import ActionProposal, ActionType
from .policy import Policy


def main() -> None:
    parser = argparse.ArgumentParser(description="Vitrin AI safety-core demo (simulation only)")
    parser.add_argument("--action", choices=[x.value for x in ActionType], required=True)
    parser.add_argument("--destination", required=True)
    parser.add_argument("--text", required=True)
    args = parser.parse_args()

    proposal = ActionProposal(ActionType(args.action), args.destination, args.text)
    policy = Policy(outbound_actions_enabled=False)
    record = {
        "request_id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "action": proposal.action_type.value,
        "destination": proposal.destination,
        "payload_preview": proposal.payload,
        "payload_sha256": __import__("vitrin_ai.policy", fromlist=["canonical_payload_hash"]).canonical_payload_hash(proposal),
        "mode": "simulation_only",
        "outbound_enabled": policy.outbound_actions_enabled,
        "result": "NOT_SENT — no external action was performed",
    }
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
