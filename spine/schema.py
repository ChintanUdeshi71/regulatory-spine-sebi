"""
spine/schema.py  —  the single source of truth for the graph model.

Every node and edge in Regulatory Spine is defined here. If it is not in this
file, it does not exist in the system. Each block below maps to a Part of
docs/SPEC.md, noted in the comments, so an inspector can move between the
concept and the code.

The definitions are plain Python dataclasses (database-agnostic). The graph
layer (spine/graph/) turns these into Cypher that runs on Kùzu today and Neo4j
at scale — see SPEC Part 11 on modularity.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from enum import Enum
from typing import Optional


# =====================================================================
# SECTION 1 — CONTROLLED VOCABULARIES  (SPEC Parts 1-5)
# These enums keep extraction honest: the maker must choose from a fixed
# set, and every value here matches config/taxonomy.yaml.
# =====================================================================

# --- 1a. The three branches of authority (SPEC Part 1) ---
class InstrumentBranch(str, Enum):
    NORMATIVE = "normative"                           # Branch A - general rulebook
    ADJUDICATORY = "adjudicatory"                     # Branch B - orders vs named firms
    MARKET_INFRASTRUCTURE = "market_infrastructure"   # Branch C - exchange/depository rules


# --- 1b. Instrument types, highest legal force first (SPEC Part 1) ---
class InstrumentType(str, Enum):
    ACT = "act"                       # rank 1 - primary law (Parliament)
    RULES = "rules"                   # rank 2 - Central Government
    REGULATION = "regulation"         # rank 3 - SEBI, under s.30
    NOTIFICATION = "notification"     # rank 4 - gazetted
    MASTER_CIRCULAR = "master_circular"  # rank 5 - consolidation
    CIRCULAR = "circular"             # rank 6 - operational instruction
    GUIDELINE = "guideline"           # rank 7 - guidance
    # FAQ / Informal Guidance is deliberately NOT here: it creates no
    # obligation, so it is never a source (SPEC Part 1).


# Legal-force ranking. Lower number = higher force. Used by the
# precedence rule when two obligations conflict (SPEC Part 1).
INSTRUMENT_RANK = {
    InstrumentType.ACT: 1,
    InstrumentType.RULES: 2,
    InstrumentType.REGULATION: 3,
    InstrumentType.NOTIFICATION: 4,
    InstrumentType.MASTER_CIRCULAR: 5,
    InstrumentType.CIRCULAR: 6,
    InstrumentType.GUIDELINE: 7,
}


# --- 1c. Obligation levels (SPEC Part 4) ---
# The level decides how proof works and how a gap is detected.
class ObligationLevel(str, Enum):
    ENTITY = "entity"            # a standing state of the firm
    TRANSACTION = "transaction"  # fires once per event (Para 46 is here)
    PERIODIC = "periodic"        # recurs on a calendar


# --- 1d. Status of an obligation version on the time axis (SPEC Part 2) ---
class ObligationStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    AMENDED = "amended"
    REPEALED = "repealed"
    PROPOSED = "proposed"


# --- 1e. How an effective date is expressed (SPEC Part 2) ---
# Real SEBI amendments are not always a plain calendar date.
class ValidFromState(str, Enum):
    RESOLVED = "resolved"                        # a known calendar date
    RELATIVE_UNRESOLVED = "relative_unresolved"  # "six months from issuance"
    CONDITIONAL_PENDING = "conditional_pending"  # "after exchanges issue guidelines"


class TriggerStatus(str, Enum):
    NA = "na"
    PENDING = "pending"
    FULFILLED = "fulfilled"
    OVERRIDDEN = "overridden"


# --- 1f. Supersession types — how a version replaces another (SPEC Part 3) ---
class SupersessionType(str, Enum):
    SUPERSEDE_DOCUMENT = "supersede_document"
    RESCIND = "rescind"
    REPEAL = "repeal"
    WITHDRAW = "withdraw"
    AMEND = "amend"
    SUBSTITUTE = "substitute"
    REPLACE = "replace"
    INSERT = "insert"
    OMIT = "omit"
    ADD_PROVISO = "add_proviso"
    ADD_EXPLANATION = "add_explanation"
    SPLIT = "split"
    MERGE = "merge"
    EXTEND_APPLICABILITY = "extend_applicability"
    RESTRICT_APPLICABILITY = "restrict_applicability"
    CHANGE_EFFECTIVE_DATE = "change_effective_date"
    REVIVE = "revive"


# The level of the document anatomy an amendment acts on (SPEC Part 3).
class SupersessionLevel(str, Enum):
    DOCUMENT = "document"
    CHAPTER = "chapter"
    PARAGRAPH = "paragraph"
    SUB_PARAGRAPH = "sub_paragraph"
    OBLIGATION = "obligation"


# --- 1g. Gap lifecycle (SPEC Part 5) ---
class GapState(str, Enum):
    OPEN = "open"
    REMEDIATING = "remediating"
    CLOSED = "closed"
    ACCEPTED_RISK = "accepted_risk"


# --- 1h. Audit event types (SPEC Part 6) ---
# Every state change is one of these, logged into the hash chain.
class AuditEventType(str, Enum):
    DOCUMENT_INGESTED = "document_ingested"
    OBLIGATION_EXTRACTED = "obligation_extracted"
    EXTRACTION_VERIFIED = "extraction_verified"
    OBLIGATION_APPROVED = "obligation_approved"
    OBLIGATION_REJECTED = "obligation_rejected"
    VERSION_SUPERSEDED = "version_superseded"
    EVIDENCE_SUBMITTED = "evidence_submitted"
    DECISION_RECORDED = "decision_recorded"
    GAP_DETECTED = "gap_detected"
    GAP_REMEDIATED = "gap_remediated"
    QUERY_RUN = "query_run"


# =====================================================================
# SECTION 2 — AUTHORITY-AXIS NODES  (SPEC Part 1)
# The documents and their internal anatomy: Instrument -> Chapter ->
# Clause. The Clause is the provenance anchor everything traces back to.
# =====================================================================

@dataclass
class Instrument:
    """A legal document on the authority axis (Act, Regulation, Circular...)."""
    instrument_id: str                 # stable key, e.g. "MC-SB-2025-06-17"
    instrument_type: str               # InstrumentType value
    instrument_branch: str             # InstrumentBranch value
    rank: int                          # from INSTRUMENT_RANK
    title: str
    reference_number: str              # e.g. SEBI/HO/MIRSD/.../2025/90
    issue_date: Optional[str] = None
    effective_date: Optional[str] = None
    issuer: str = "SEBI"
    issuer_type: Optional[str] = None  # exchange / clearing_corporation / depository
    enabling_provision: Optional[str] = None  # self-cited parent authority (Part 1)
    parent_instrument_ref: Optional[str] = None
    document_hash: Optional[str] = None       # SHA-256 of the source PDF
    supersedes_ref: Optional[str] = None      # prior edition it replaces
    source_path: Optional[str] = None


@dataclass
class Chapter:
    """A top-level division of a document."""
    chapter_id: str
    instrument_id: str
    number: str
    title: str
    order: int = 0


@dataclass
class Clause:
    """A numbered provision. THE provenance anchor — obligations cite this."""
    clause_id: str
    instrument_id: str
    chapter_id: Optional[str]
    clause_reference: str              # "46.1", "Reg 17"
    heading: Optional[str]
    verbatim_text: str                 # the exact source words
    char_start: Optional[int] = None
    char_end: Optional[int] = None


# =====================================================================
# SECTION 3 — TIME-AXIS NODES  (SPEC Part 2)
# An obligation has a stable identity and many versions over time. An
# amendment closes one version and opens another; nothing is deleted.
# =====================================================================

@dataclass
class ObligationIdentity:
    """The stable thread that persists across every amendment."""
    obligation_identity_id: str
    short_name: str                    # human handle, e.g. "unpaid-securities-cuspa"
    participant_category: str


@dataclass
class ObligationVersion:
    """
    The content of an obligation during ONE validity window. This is the hub
    node of the whole graph. Grouped by concern for readability; every field
    maps to SPEC Part 12.
    """
    version_id: str
    obligation_identity_id: str
    version_number: int

    # --- time axis (SPEC Part 2): validity date + record date ---
    valid_from: Optional[str]                 # validity date, or None if unresolved
    valid_from_state: str                     # ValidFromState
    valid_from_condition: Optional[str]       # text of a conditional trigger
    trigger_status: str                       # TriggerStatus
    valid_to: Optional[str]                   # closed when superseded
    status: str                               # ObligationStatus
    recorded_at: str                          # record date (when system learnt)

    # --- authority axis (SPEC Part 1) ---
    source_instrument_id: str
    instrument_rank: int
    instrument_branch: str
    enabling_provision: Optional[str]
    binding_scope: str = "legally_binding"

    # --- provenance (SPEC Part 6): trace back to source ---
    source_clause_id: str = ""
    clause_reference: str = ""
    verbatim_snippet: str = ""
    source_document_hash: str = ""

    # --- obligation content ---
    obligated_party: str = ""
    obligation_level: str = ObligationLevel.ENTITY.value
    action: str = ""
    condition: Optional[str] = None
    deadline: Optional[str] = None
    evidence_type: Optional[str] = None
    obligation_type: str = "operational"
    plain_language: str = ""                   # broker-facing rewrite (SPEC Part 10 UI)

    # --- applicability (SPEC Part 5): who it binds ---
    participant_category: str = "stock_broker"
    participant_sub_category: Optional[str] = None
    applicable_segment: Optional[str] = None
    client_category: Optional[str] = None
    cross_participant: bool = False

    # --- amendment linkage (SPEC Part 3) ---
    supersession_type: Optional[str] = None
    supersession_level: Optional[str] = None
    savings_clause_applies: bool = False
    savings_clause_text: Optional[str] = None

    # --- assurance (carried from the RegLens maker-checker pipeline, SPEC Part 6) ---
    confidence: Optional[float] = None
    model_version: Optional[str] = None
    decision_history: Optional[str] = None     # JSON of maker/checker turns
    approval_signature: Optional[str] = None   # approving officer id
    approved_at: Optional[str] = None
    maker_cost_usd: Optional[float] = None
    checker_cost_usd: Optional[float] = None
    cost_usd: Optional[float] = None


# =====================================================================
# SECTION 4 — COMPLIANCE-MANAGEMENT NODES  (SPEC Parts 5, 7, 9)
# The operational half: processes, evidence, gaps, and the decision
# records that prove what the entity actually did.
# =====================================================================

@dataclass
class Process:
    """An operational workflow of the firm (settlement, onboarding...)."""
    process_id: str
    name: str
    description: Optional[str] = None


@dataclass
class Participant:
    """A regulated entity being assessed (the broker in the demo)."""
    participant_id: str
    name: str
    participant_category: str
    sub_category: Optional[str] = None
    segments: Optional[str] = None     # comma-separated for the demo


@dataclass
class Evidence:
    """Proof that an obligation was met, scoped to a window/event (SPEC Part 5)."""
    evidence_id: str
    evidence_type: str
    participant_id: str
    submitted_at: str
    submitted_by: str
    covers_period_start: Optional[str] = None
    covers_period_end: Optional[str] = None
    covering_ref: Optional[str] = None   # transaction id or entity-state ref
    artifact_hash: Optional[str] = None


@dataclass
class Policy:
    """
    An approved standing decision (e.g. a CCO-approved policy) that individual
    decisions descend from (SPEC Part 9). This is what makes a transaction-level
    action defensible: it was 'made under' an approved policy, not ad-hoc.
    """
    policy_id: str
    participant_id: str
    name: str
    approved_by: str                    # e.g. "Chief Compliance Officer (CO-014)"
    approved_at: str
    document_hash: Optional[str] = None


@dataclass
class Decision:
    """
    A logged compliance decision the entity took (SPEC Part 9). Answers the
    regulator's real question: what was decided, when, by whom, and under what
    approved authority.
    """
    decision_id: str
    participant_id: str
    obligation_version_id: str
    level: str                          # entity / transaction / periodic
    what: str                           # what was decided or done
    decided_at: str                     # exact date + time
    who: str                            # responsible actor
    made_under_policy_id: Optional[str] = None   # the approved basis (SPEC Part 9)
    evidence_ref: Optional[str] = None


@dataclass
class Gap:
    """A first-class record of an unmet obligation and its remediation (SPEC Part 5)."""
    gap_id: str
    obligation_version_id: str
    participant_id: str
    level: str
    severity: str
    detected_at: str
    detected_basis: str
    state: str = GapState.OPEN.value
    remediation_action: Optional[str] = None
    remediated_at: Optional[str] = None
    remediated_by: Optional[str] = None


# =====================================================================
# SECTION 5 — THE AUDIT CHAIN  (SPEC Part 6)
# Every state change is one append-only, hash-linked event. Altering a
# past event breaks the chain and is detectable (the tamper test).
# =====================================================================

@dataclass
class AuditEvent:
    """A single, chained, tamper-evident entry in the audit trail."""
    event_id: str
    event_type: str                    # AuditEventType
    actor: str                         # officer id / model version / system
    timestamp: str                     # record date/time
    subject_ref: str                   # what it acted on
    seq: int                           # monotonic sequence number
    inputs_digest: Optional[str] = None
    prev_event_hash: Optional[str] = None
    this_event_hash: Optional[str] = None


# =====================================================================
# SECTION 6 — EDGE TYPES
# Kept as constants so queries and the graph DDL never disagree on a
# string. Grouped by the axis / concern they belong to.
# =====================================================================

class Edge:
    # authority axis
    HAS_CHAPTER = "HAS_CHAPTER"            # Instrument -> Chapter
    CONTAINS = "CONTAINS"                  # Chapter -> Clause
    CREATES_OBLIGATION = "CREATES_OBLIGATION"  # Clause -> ObligationVersion
    ENABLED_BY = "ENABLED_BY"             # Instrument -> Instrument (parent authority)
    # time axis
    HAS_VERSION = "HAS_VERSION"           # ObligationIdentity -> ObligationVersion
    SUPERSEDES = "SUPERSEDES"             # ObligationVersion -> ObligationVersion
    DEEMED_UNDER = "DEEMED_UNDER"         # old -> new version (savings clause)
    AMENDED_BY = "AMENDED_BY"             # Instrument -> Instrument
    # applicability + operations
    APPLIES_TO = "APPLIES_TO"             # ObligationVersion -> Participant
    TOUCHES = "TOUCHES"                   # ObligationVersion -> Process
    REQUIRES_EVIDENCE = "REQUIRES_EVIDENCE"  # ObligationVersion -> (evidence_type)
    SATISFIES = "SATISFIES"              # Evidence -> ObligationVersion
    HAS_GAP = "HAS_GAP"                   # Participant -> Gap
    GAP_ON = "GAP_ON"                     # Gap -> ObligationVersion
    # decision records (SPEC Part 9)
    DECIDES = "DECIDES"                   # Participant -> Decision
    MADE_UNDER = "MADE_UNDER"             # Decision -> Policy
    ANSWERS = "ANSWERS"                   # Decision -> ObligationVersion
    APPROVED_BY = "APPROVED_BY"           # Policy -> actor
    # audit
    AUDIT_NEXT = "AUDIT_NEXT"             # AuditEvent -> AuditEvent (the chain)


# =====================================================================
# SECTION 7 — SMALL HELPERS
# =====================================================================

def to_props(obj) -> dict:
    """Dataclass -> plain dict for parameterised Cypher, dropping None values."""
    return {k: v for k, v in asdict(obj).items() if v is not None}
