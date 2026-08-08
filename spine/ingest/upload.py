"""
spine/ingest/upload.py  —  add a NEW document to an EXISTING graph.

This is the live mechanism behind "dynamic regulatory translation" (SPEC Part 8)
and the modularity promise (SPEC Part 11): a user uploads a new SEBI circular and
it threads itself into the graph already there, WITHOUT any code change.

What happens when a document is uploaded:
  1. INGEST   — hash it, split it into clauses (the same reader as always).
  2. REGISTER — add it as a new Instrument node on the authority axis.
  3. DETECT   — read its opening text for what it amends ("amends Paragraph 46
                of the Master Circular..."), so it can be linked to existing
                obligations rather than landing in isolation.
  4. EXTRACT  — draft obligations from its clauses (maker-checker). In review
                mode (no key) this step is skipped and the clauses are shown for
                a human to confirm; with a key it runs the real pipeline.
  5. THREAD   — new obligation versions attach to the EXISTING identities they
                amend, the old versions are closed (not deleted), and every
                step is written to the audit chain.

The key point for inspection: nothing here is special-cased to Para 46. Any
SEBI circular that amends anything already in the graph is handled by the same
append-only logic.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from spine.audit.chain import AuditChain
from spine.graph.store import GraphStore
from spine.ingest.reader import IngestedDocument, ingest_pdf
from spine.schema import AuditEventType, Instrument


# =====================================================================
# SECTION 1 — WHAT UPLOAD DETECTS
# =====================================================================

@dataclass
class AmendmentIntent:
    """What a newly uploaded document says it changes."""
    amends_document: Optional[str] = None    # e.g. "Master Circular for Stock Brokers"
    amends_clause: Optional[str] = None       # e.g. "46"
    enabling_provision: Optional[str] = None  # the self-cited authority chain
    raw_evidence: str = ""                     # the sentence we detected it from


# =====================================================================
# SECTION 2 — DETECTING AMENDMENT INTENT FROM THE TEXT
# SEBI circulars state what they amend in fairly regular language near the
# top. We read that so the new document links to what it changes.
# =====================================================================

# "amend Paragraph 46 of the Master Circular"
_AMENDS = re.compile(
    r"amend(?:s|ed|ment to)?\s+(?:paragraph|para|clause|regulation)\s+"
    r"([0-9]+(?:\.[0-9]+)*)",
    re.IGNORECASE,
)
# "of the Master Circular for Stock Brokers dated ..."
_OF_DOC = re.compile(r"of the ([A-Z][A-Za-z’' ]+?(?:Circular|Regulations|Master Circular))", re.IGNORECASE)
# "issued ... under Section 11(1) ... read with Regulation 50 ..."
_ENABLING = re.compile(
    r"(?:powers?\s+conferred\s+under|in exercise of powers).{0,400}",
    re.IGNORECASE | re.DOTALL,
)


def detect_amendment_intent(doc: IngestedDocument) -> AmendmentIntent:
    """Read a document's text for what it amends and under what authority."""
    head = doc.full_text[:4000]  # the intent is always stated up front

    intent = AmendmentIntent()

    m = _AMENDS.search(head)
    if m:
        intent.amends_clause = m.group(1)
        intent.raw_evidence = head[max(0, m.start() - 40): m.end() + 40].strip()

    d = _OF_DOC.search(head)
    if d:
        intent.amends_document = d.group(1).strip()

    e = _ENABLING.search(doc.full_text)
    if e:
        # keep the enabling sentence compact
        intent.enabling_provision = re.sub(r"\s+", " ", e.group(0)).strip()[:300]

    return intent


# =====================================================================
# SECTION 3 — THE UPLOAD HANDLER
# Ties ingest + register + detect together. Extraction/threading is invoked
# by the caller (app) so the no-key review path can stop after detection.
# =====================================================================

@dataclass
class UploadResult:
    document_hash: str
    clause_count: int
    intent: AmendmentIntent
    instrument_id: str
    matched_identity: Optional[str] = None   # existing identity it will amend, if found


def register_uploaded_document(
    store: GraphStore,
    chain: AuditChain,
    pdf_path: str,
    title: str,
    reference_number: str,
    issue_date: str,
    instrument_type: str = "circular",
    rank: int = 6,
) -> UploadResult:
    """
    Ingest and register a newly uploaded document, and detect what it amends.
    Returns an UploadResult the UI can show. Does NOT itself extract or thread —
    that is the caller's next step, so review mode can pause here for a human.
    """
    # 1. ingest (hash + split) — identical to how the corpus was loaded
    doc = ingest_pdf(pdf_path)

    # 2. detect what it amends
    intent = detect_amendment_intent(doc)

    # 3. register as a new instrument on the authority axis
    instrument_id = f"UP-{doc.document_hash[:8]}"
    inst = Instrument(
        instrument_id=instrument_id,
        instrument_type=instrument_type,
        instrument_branch="normative",
        rank=rank,
        title=title,
        reference_number=reference_number,
        issue_date=issue_date,
        enabling_provision=intent.enabling_provision,
        document_hash=doc.document_hash,
        source_path=pdf_path,
    )
    store.insert_node("Instrument", inst)
    chain.append(AuditEventType.DOCUMENT_INGESTED, actor="uploaded-by-user",
                 subject_ref=instrument_id, inputs_digest=doc.document_hash)

    # 4. try to match the amended clause to an existing obligation identity,
    #    so threading has a target. We look for an obligation whose clause
    #    reference matches what the new document says it amends.
    matched_identity = None
    if intent.amends_clause:
        rows = store.query(
            """
            MATCH (ov:ObligationVersion)
            WHERE ov.clause_reference = $ref
               OR ov.clause_reference STARTS WITH $refdot
            RETURN ov.obligation_identity_id AS oid LIMIT 1
            """,
            {"ref": intent.amends_clause, "refdot": intent.amends_clause + "."},
        )
        if rows:
            matched_identity = rows[0]["oid"]

    return UploadResult(
        document_hash=doc.document_hash,
        clause_count=len(doc.clauses),
        intent=intent,
        instrument_id=instrument_id,
        matched_identity=matched_identity,
    )
