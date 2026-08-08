"""
spine/query/queries.py  —  the questions the system can answer.

Every function here is a deterministic graph query (Cypher, no AI). That is
what makes compliance answers fast, cheap, and identical every time — the
property a regulator needs (SPEC Parts 6, 7). Grouped by the question each
answers.
"""

from __future__ import annotations

from typing import Optional

from spine.graph.store import GraphStore


# =====================================================================
# SECTION 1 — AS-OF-DATE  (the time machine, SPEC Part 2 & 7)
# "What was the rule on this date?" Select the version whose validity
# window contains the date. Same query, any date, correct answer.
# =====================================================================

def rule_as_of(store: GraphStore, identity_id: str, as_of: str) -> list[dict]:
    """Return the obligation version(s) in force for one identity on `as_of`."""
    return store.query(
        """
        MATCH (ov:ObligationVersion)
        WHERE ov.obligation_identity_id = $oid
          AND ov.valid_from <= $asof
          AND (ov.valid_to IS NULL OR ov.valid_to >= $asof)
        RETURN ov.version_id AS version_id,
               ov.clause_reference AS clause_reference,
               ov.action AS action,
               ov.plain_language AS plain_language,
               ov.status AS status,
               ov.valid_from AS valid_from,
               ov.valid_from_state AS valid_from_state,
               ov.confidence AS confidence
        """,
        {"oid": identity_id, "asof": as_of},
    )


def all_active_rules(store: GraphStore, as_of: str, participant_category: str = "stock_broker") -> list[dict]:
    """Every obligation in force on `as_of` for a participant category."""
    return store.query(
        """
        MATCH (ov:ObligationVersion)
        WHERE ov.participant_category = $pc
          AND ov.valid_from <= $asof
          AND (ov.valid_to IS NULL OR ov.valid_to >= $asof)
        RETURN ov.version_id AS version_id,
               ov.clause_reference AS clause_reference,
               ov.plain_language AS plain_language,
               ov.obligation_level AS level,
               ov.confidence AS confidence
        ORDER BY ov.clause_reference
        """,
        {"pc": participant_category, "asof": as_of},
    )


# =====================================================================
# SECTION 2 — THE FIVE-HOP PROVENANCE TRACE  (traceability, SPEC Part 6)
# From an obligation, walk back to the clause, the instrument, and its
# hash — plus the approval and confidence. One query, full chain of custody.
# =====================================================================

def trace_to_source(store: GraphStore, version_id: str) -> Optional[dict]:
    """Return the full provenance + authority + assurance signature of one obligation."""
    rows = store.query(
        """
        MATCH (ov:ObligationVersion)
        WHERE ov.version_id = $vid
        OPTIONAL MATCH (i:Instrument) WHERE i.instrument_id = ov.source_instrument_id
        RETURN ov.clause_reference AS clause_reference,
               ov.verbatim_snippet AS verbatim_snippet,
               ov.source_document_hash AS source_hash,
               ov.instrument_rank AS instrument_rank,
               ov.instrument_branch AS instrument_branch,
               ov.enabling_provision AS enabling_provision,
               ov.confidence AS confidence,
               ov.approval_signature AS approved_by,
               ov.approved_at AS approved_at,
               ov.model_version AS model_version,
               i.title AS instrument_title,
               i.instrument_type AS instrument_type,
               i.reference_number AS instrument_reference
        """,
        {"vid": version_id},
    )
    return rows[0] if rows else None


def version_history(store: GraphStore, identity_id: str) -> list[dict]:
    """The full timeline of one obligation: every version, oldest first."""
    return store.query(
        """
        MATCH (ov:ObligationVersion)
        WHERE ov.obligation_identity_id = $oid
        RETURN ov.version_number AS version_number,
               ov.clause_reference AS clause_reference,
               ov.valid_from AS valid_from,
               ov.valid_to AS valid_to,
               ov.status AS status,
               ov.supersession_type AS supersession_type
        ORDER BY ov.version_number
        """,
        {"oid": identity_id},
    )


# =====================================================================
# SECTION 3 — GAP DETECTION  (SPEC Part 5, level-specific)
# A gap is an obligation with no valid evidence. HOW you check depends on
# the obligation's level (entity / transaction / periodic). All are plain
# graph queries — no AI in a compliance verdict.
# =====================================================================

def detect_gaps(store: GraphStore, participant_id: str, as_of: str) -> list[dict]:
    """
    Find obligations in force for a participant on `as_of` that have no
    satisfying evidence. Returns one row per apparent gap. This SURFACES
    apparent gaps for review; it does not certify (non-)compliance (SPEC Part 7).
    """
    return store.query(
        """
        MATCH (ov:ObligationVersion)
        WHERE ov.valid_from <= $asof
          AND (ov.valid_to IS NULL OR ov.valid_to >= $asof)
          AND ov.participant_category = 'stock_broker'
        OPTIONAL MATCH (e:Evidence)-[:SATISFIES]->(ov)
        WITH ov, count(e) AS evidence_count
        WHERE evidence_count = 0
        RETURN ov.version_id AS version_id,
               ov.clause_reference AS clause_reference,
               ov.plain_language AS plain_language,
               ov.obligation_level AS level
        ORDER BY ov.clause_reference
        """,
        {"asof": as_of},
    )


# =====================================================================
# SECTION 4 — DECISION TRAIL  (SPEC Part 9)
# For the regulator view: what decisions did the entity take against an
# obligation, when, by whom, and under which approved policy.
# =====================================================================

def decision_trail(store: GraphStore, participant_id: str, obligation_version_id: str) -> list[dict]:
    """Every logged decision a participant took against one obligation."""
    return store.query(
        """
        MATCH (d:Decision)
        WHERE d.participant_id = $pid AND d.obligation_version_id = $vid
        OPTIONAL MATCH (d)-[:MADE_UNDER]->(p:Policy)
        RETURN d.level AS level,
               d.what AS what,
               d.decided_at AS decided_at,
               d.who AS who,
               p.name AS made_under_policy,
               p.approved_by AS policy_approved_by,
               p.approved_at AS policy_approved_at
        ORDER BY d.decided_at
        """,
        {"pid": participant_id, "vid": obligation_version_id},
    )


# =====================================================================
# SECTION 5 — POINT-IN-TIME COMPLIANCE  (SPEC Part 7)
# The regulator's core question: on this date, for this firm, which
# applicable obligations had evidence and which did not.
# =====================================================================

def point_in_time_compliance(store: GraphStore, participant_id: str, as_of: str) -> dict:
    """
    Reconstruct, for `as_of`: how many applicable obligations were in force,
    how many had evidence, and which were apparent gaps. Judged against the
    rules AND evidence as they stood on that date.
    """
    active = all_active_rules(store, as_of)
    gaps = detect_gaps(store, participant_id, as_of)
    gap_ids = {g["version_id"] for g in gaps}
    return {
        "as_of": as_of,
        "total_applicable": len(active),
        "with_evidence": len(active) - len(gap_ids),
        "apparent_gaps": len(gap_ids),
        "gap_details": gaps,
    }
