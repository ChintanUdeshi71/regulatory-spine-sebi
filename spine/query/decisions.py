"""
spine/query/decisions.py  —  the regulator's decision-inspection workflow.

Built around how a regulator actually works in a site visit or virtual inquiry
(SPEC Part 9): they describe what they want, see what the system holds that
matches, then export it — as a clean, interoperable file, with the audit logs,
so it flows into their own systems.

The loop this module supports:
  1. DESCRIBE — the regulator picks plain-word filters (obligation, date range,
                level). No free text, no AI — reliable and reproducible.
  2. OFFER    — summarise() returns what is available for those filters, so the
                regulator sees the shape of the data before exporting.
  3. EXPORT   — export_csv() / export_json() return the matching decisions AND
                their audit-log entries, in standard formats.

Interoperability: decisions are exported as flat CSV (opens anywhere) and as
JSON (machine-readable), both with the audit trail attached, so any regulator
day-cut can ingest them.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from typing import Optional

from spine.graph.store import GraphStore


# =====================================================================
# SECTION 1 — THE FILTER  (what the regulator described they want)
# =====================================================================

@dataclass
class DecisionFilter:
    """Plain-word filter choices. Any field left None means 'all'."""
    obligation_reference: Optional[str] = None   # e.g. "46.1" (or "46" for all 46.x)
    level: Optional[str] = None                   # entity / transaction / periodic
    date_from: Optional[str] = None               # ISO date, inclusive
    date_to: Optional[str] = None                 # ISO date, inclusive
    participant_id: Optional[str] = None


def _where_and_params(f: DecisionFilter) -> tuple[str, dict]:
    """Build the WHERE clause and parameters from the filter choices."""
    clauses = []
    params: dict = {}
    if f.participant_id:
        clauses.append("d.participant_id = $pid")
        params["pid"] = f.participant_id
    if f.level:
        clauses.append("d.level = $level")
        params["level"] = f.level
    if f.date_from:
        clauses.append("d.decided_at >= $dfrom")
        params["dfrom"] = f.date_from
    if f.date_to:
        # add a day-end so an inclusive date match works on ISO datetimes
        clauses.append("d.decided_at <= $dto")
        params["dto"] = f.date_to + "T23:59:59+05:30"
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


# =====================================================================
# SECTION 2 — FETCH THE MATCHING DECISIONS  (with obligation + policy joined)
# =====================================================================

def fetch_decisions(store: GraphStore, f: DecisionFilter) -> list[dict]:
    """Return the full decision records matching the filter, with their links."""
    where, params = _where_and_params(f)
    rows = store.query(
        f"""
        MATCH (d:Decision)
        {where}
        OPTIONAL MATCH (d)-[:MADE_UNDER]->(p:Policy)
        OPTIONAL MATCH (ov:ObligationVersion)
            WHERE ov.version_id = d.obligation_version_id
        RETURN d.decision_id AS decision_id,
               d.level AS level,
               d.what AS decision,
               d.decided_at AS decided_at,
               d.who AS who,
               d.obligation_version_id AS obligation_version_id,
               ov.clause_reference AS obligation_reference,
               ov.plain_language AS obligation,
               p.name AS made_under_policy,
               p.approved_by AS policy_approved_by,
               p.approved_at AS policy_approved_at,
               d.evidence_ref AS evidence_ref
        ORDER BY d.decided_at
        """,
        params,
    )
    # obligation_reference filter is applied here (post-join) so "46" matches "46.x"
    if f.obligation_reference:
        ref = f.obligation_reference
        rows = [r for r in rows
                if (r.get("obligation_reference") or "") == ref
                or (r.get("obligation_reference") or "").startswith(ref + ".")]
    return rows


# =====================================================================
# SECTION 3 — OFFER  (what is available for these choices)
# =====================================================================

def summarise(store: GraphStore, f: DecisionFilter) -> dict:
    """
    Tell the regulator what the system holds for their filter, BEFORE exporting.
    This is the 'offer' step of the loop.
    """
    rows = fetch_decisions(store, f)
    by_level: dict[str, int] = {}
    for r in rows:
        by_level[r["level"]] = by_level.get(r["level"], 0) + 1
    dates = [r["decided_at"] for r in rows if r.get("decided_at")]
    return {
        "total": len(rows),
        "by_level": by_level,
        "earliest": min(dates) if dates else None,
        "latest": max(dates) if dates else None,
        "rows": rows,
    }


# =====================================================================
# SECTION 4 — THE AUDIT LOGS THAT GO WITH THE DECISIONS
# A regulator export must carry the logs, not just the decisions.
# =====================================================================

def fetch_audit_for_decisions(store: GraphStore, decision_ids: list[str]) -> list[dict]:
    """Return audit-log entries whose subject is one of these decisions."""
    if not decision_ids:
        return []
    rows = store.query(
        """
        MATCH (a:AuditEvent)
        WHERE a.subject_ref IN $ids
        RETURN a.seq AS seq, a.event_type AS event_type, a.actor AS actor,
               a.timestamp AS timestamp, a.subject_ref AS subject_ref,
               a.this_event_hash AS hash
        ORDER BY a.seq
        """,
        {"ids": decision_ids},
    )
    return rows


# =====================================================================
# SECTION 5 — EXPORT  (interoperable formats a regulator can take away)
# =====================================================================

def export_json(store: GraphStore, f: DecisionFilter) -> str:
    """Export matching decisions + their audit logs as JSON (machine-readable)."""
    decisions = fetch_decisions(store, f)
    ids = [d["decision_id"] for d in decisions]
    payload = {
        "filter": f.__dict__,
        "generated_at": _now(),
        "decision_count": len(decisions),
        "decisions": decisions,
        "audit_log": fetch_audit_for_decisions(store, ids),
    }
    return json.dumps(payload, indent=2, default=str)


def export_csv(store: GraphStore, f: DecisionFilter) -> str:
    """Export matching decisions as flat CSV (opens in any spreadsheet)."""
    decisions = fetch_decisions(store, f)
    buf = io.StringIO()
    if not decisions:
        return "no decisions matched the filter\n"
    writer = csv.DictWriter(buf, fieldnames=list(decisions[0].keys()))
    writer.writeheader()
    for d in decisions:
        writer.writerow(d)
    return buf.getvalue()


def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
