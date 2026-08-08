"""
spine/audit/chain.py  —  the tamper-evident audit trail (SPEC Part 6).

Every state-changing action in the system (a document ingested, an obligation
approved, a gap detected, a decision recorded) is written here as an AuditEvent.
The events form a hash chain: each event stores the hash of the event before it,
so if any past event is altered or removed, the chain no longer verifies and the
tampering is detectable. This is what the demo's "tamper test" exercises.

Design choices for inspection:
  * append-only — there is no update or delete method, by design;
  * deterministic hashing — the same event content always yields the same hash;
  * self-verifying — verify_chain() walks the whole chain and reports the first
    break, if any.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Optional

from spine.schema import AuditEvent, AuditEventType


# =====================================================================
# SECTION 1 — HASHING ONE EVENT
# The hash covers the event's content AND the previous event's hash, which
# is what links the chain together.
# =====================================================================

def _event_hash(
    seq: int,
    event_type: str,
    actor: str,
    timestamp: str,
    subject_ref: str,
    inputs_digest: Optional[str],
    prev_event_hash: Optional[str],
) -> str:
    """
    Compute the SHA-256 for one event. Every field that matters is included,
    plus the previous event's hash — so changing any earlier event cascades
    and breaks every hash after it.
    """
    payload = {
        "seq": seq,
        "event_type": event_type,
        "actor": actor,
        "timestamp": timestamp,
        "subject_ref": subject_ref,
        "inputs_digest": inputs_digest or "",
        "prev_event_hash": prev_event_hash or "",
    }
    # sort_keys makes the serialisation deterministic, so the hash is stable
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


# =====================================================================
# SECTION 2 — THE AUDIT LOG
# An append-only list of events. In the demo it persists to a JSON file;
# the same interface would sit on a database table in production.
# =====================================================================

class AuditChain:
    """An append-only, hash-linked log of everything the system did."""

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []

    # ---- appending (the ONLY way to add; there is no edit or delete) ----
    def append(
        self,
        event_type: AuditEventType | str,
        actor: str,
        subject_ref: str,
        inputs_digest: Optional[str] = None,
        timestamp: Optional[str] = None,
    ) -> AuditEvent:
        """
        Add one event to the end of the chain. Returns the created event.
        The caller supplies WHAT happened, WHO did it, and WHAT it acted on;
        the chain fills in the sequence number, timestamp, and the two hashes.
        """
        seq = len(self._events)
        prev_hash = self._events[-1].this_event_hash if self._events else None
        ts = timestamp or datetime.now(timezone.utc).isoformat()
        etype = event_type.value if isinstance(event_type, AuditEventType) else event_type

        this_hash = _event_hash(
            seq=seq,
            event_type=etype,
            actor=actor,
            timestamp=ts,
            subject_ref=subject_ref,
            inputs_digest=inputs_digest,
            prev_event_hash=prev_hash,
        )

        event = AuditEvent(
            event_id=f"AE-{seq:06d}",
            event_type=etype,
            actor=actor,
            timestamp=ts,
            subject_ref=subject_ref,
            seq=seq,
            inputs_digest=inputs_digest,
            prev_event_hash=prev_hash,
            this_event_hash=this_hash,
        )
        self._events.append(event)
        return event

    # ---- reading ----
    @property
    def events(self) -> list[AuditEvent]:
        return list(self._events)

    def for_subject(self, subject_ref: str) -> list[AuditEvent]:
        """All events touching one subject — e.g. the trail for one obligation."""
        return [e for e in self._events if e.subject_ref == subject_ref]

    # =================================================================
    # SECTION 3 — VERIFICATION  (the tamper test)
    # Recompute every hash from scratch and confirm it matches what was
    # stored and that each event correctly points at the previous one.
    # =================================================================
    def verify_chain(self) -> dict:
        """
        Walk the whole chain and check integrity. Returns a report:
          {'intact': bool, 'length': int, 'broken_at': Optional[int], 'reason': str}
        If anyone altered a past event, this finds the first broken link.
        """
        prev_hash: Optional[str] = None
        for e in self._events:
            # (a) does each event point at the actual previous hash?
            if e.prev_event_hash != prev_hash:
                return {
                    "intact": False,
                    "length": len(self._events),
                    "broken_at": e.seq,
                    "reason": f"event {e.seq} prev-hash link does not match the chain",
                }
            # (b) does the event's own hash still match its content?
            recomputed = _event_hash(
                seq=e.seq,
                event_type=e.event_type,
                actor=e.actor,
                timestamp=e.timestamp,
                subject_ref=e.subject_ref,
                inputs_digest=e.inputs_digest,
                prev_event_hash=e.prev_event_hash,
            )
            if recomputed != e.this_event_hash:
                return {
                    "intact": False,
                    "length": len(self._events),
                    "broken_at": e.seq,
                    "reason": f"event {e.seq} content was altered after it was written",
                }
            prev_hash = e.this_event_hash

        return {
            "intact": True,
            "length": len(self._events),
            "broken_at": None,
            "reason": "all events verified; chain intact",
        }

    # =================================================================
    # SECTION 4 — PERSISTENCE
    # =================================================================
    def to_list(self) -> list[dict]:
        """Serialise the whole chain (for saving to data/prebuilt/)."""
        return [asdict(e) for e in self._events]

    @classmethod
    def from_list(cls, rows: list[dict]) -> "AuditChain":
        """Rebuild a chain from saved rows (order preserved)."""
        chain = cls()
        chain._events = [AuditEvent(**row) for row in rows]
        return chain
