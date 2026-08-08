"""
spine/graph/ddl.py  —  the graph schema, as Cypher DDL.

This creates the node tables and relationship tables in the graph database,
one per type defined in spine/schema.py. Written for Kùzu (embedded, used in
the demo) but the structure maps directly to Neo4j for production scale
(SPEC Part 11).

Kùzu is strongly typed and needs an explicit schema (unlike Neo4j's optional
schema), which is actually good for inspection: the shape of every node is
declared up front, right here.

Each CREATE NODE TABLE below lists the properties that node carries. They mirror
the dataclasses in schema.py — kept deliberately parallel so the two never drift.
"""

# =====================================================================
# SECTION 1 — NODE TABLES
# One table per node type. PRIMARY KEY is the stable id for that node.
# =====================================================================

NODE_TABLES = [
    # --- authority axis (SPEC Part 1) ---
    """
    CREATE NODE TABLE IF NOT EXISTS Instrument(
        instrument_id STRING,
        instrument_type STRING,
        instrument_branch STRING,
        rank INT64,
        title STRING,
        reference_number STRING,
        issue_date STRING,
        effective_date STRING,
        issuer STRING,
        issuer_type STRING,
        enabling_provision STRING,
        parent_instrument_ref STRING,
        document_hash STRING,
        supersedes_ref STRING,
        source_path STRING,
        PRIMARY KEY (instrument_id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Clause(
        clause_id STRING,
        instrument_id STRING,
        chapter_id STRING,
        clause_reference STRING,
        heading STRING,
        verbatim_text STRING,
        char_start INT64,
        char_end INT64,
        PRIMARY KEY (clause_id)
    )
    """,
    # --- time axis (SPEC Part 2) ---
    """
    CREATE NODE TABLE IF NOT EXISTS ObligationIdentity(
        obligation_identity_id STRING,
        short_name STRING,
        participant_category STRING,
        PRIMARY KEY (obligation_identity_id)
    )
    """,
    # The hub node. Lists every field from the ObligationVersion dataclass.
    """
    CREATE NODE TABLE IF NOT EXISTS ObligationVersion(
        version_id STRING,
        obligation_identity_id STRING,
        version_number INT64,
        valid_from STRING,
        valid_from_state STRING,
        valid_from_condition STRING,
        trigger_status STRING,
        valid_to STRING,
        status STRING,
        recorded_at STRING,
        source_instrument_id STRING,
        instrument_rank INT64,
        instrument_branch STRING,
        enabling_provision STRING,
        binding_scope STRING,
        source_clause_id STRING,
        clause_reference STRING,
        verbatim_snippet STRING,
        source_document_hash STRING,
        obligated_party STRING,
        obligation_level STRING,
        action STRING,
        condition STRING,
        deadline STRING,
        evidence_type STRING,
        obligation_type STRING,
        plain_language STRING,
        participant_category STRING,
        participant_sub_category STRING,
        applicable_segment STRING,
        client_category STRING,
        cross_participant BOOLEAN,
        supersession_type STRING,
        supersession_level STRING,
        savings_clause_applies BOOLEAN,
        savings_clause_text STRING,
        confidence DOUBLE,
        model_version STRING,
        decision_history STRING,
        approval_signature STRING,
        approved_at STRING,
        maker_cost_usd DOUBLE,
        checker_cost_usd DOUBLE,
        cost_usd DOUBLE,
        PRIMARY KEY (version_id)
    )
    """,
    # --- compliance management (SPEC Parts 5, 9) ---
    """
    CREATE NODE TABLE IF NOT EXISTS Process(
        process_id STRING, name STRING, description STRING,
        PRIMARY KEY (process_id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Participant(
        participant_id STRING, name STRING, participant_category STRING,
        sub_category STRING, segments STRING,
        PRIMARY KEY (participant_id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Evidence(
        evidence_id STRING, evidence_type STRING, participant_id STRING,
        submitted_at STRING, submitted_by STRING,
        covers_period_start STRING, covers_period_end STRING,
        covering_ref STRING, artifact_hash STRING,
        PRIMARY KEY (evidence_id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Policy(
        policy_id STRING, participant_id STRING, name STRING,
        approved_by STRING, approved_at STRING, document_hash STRING,
        PRIMARY KEY (policy_id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Decision(
        decision_id STRING, participant_id STRING, obligation_version_id STRING,
        level STRING, what STRING, decided_at STRING, who STRING,
        made_under_policy_id STRING, evidence_ref STRING,
        PRIMARY KEY (decision_id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Gap(
        gap_id STRING, obligation_version_id STRING, participant_id STRING,
        level STRING, severity STRING, detected_at STRING, detected_basis STRING,
        state STRING, remediation_action STRING, remediated_at STRING,
        remediated_by STRING,
        PRIMARY KEY (gap_id)
    )
    """,
    # --- audit (SPEC Part 6) ---
    """
    CREATE NODE TABLE IF NOT EXISTS AuditEvent(
        event_id STRING, event_type STRING, actor STRING, timestamp STRING,
        subject_ref STRING, seq INT64, inputs_digest STRING,
        prev_event_hash STRING, this_event_hash STRING,
        PRIMARY KEY (event_id)
    )
    """,
]


# =====================================================================
# SECTION 2 — RELATIONSHIP TABLES
# Kùzu declares each relationship with its FROM and TO node types.
# The names match the Edge constants in schema.py.
# =====================================================================

REL_TABLES = [
    # authority axis
    "CREATE REL TABLE IF NOT EXISTS CONTAINS(FROM Instrument TO Clause)",
    "CREATE REL TABLE IF NOT EXISTS CREATES_OBLIGATION(FROM Clause TO ObligationVersion)",
    "CREATE REL TABLE IF NOT EXISTS ENABLED_BY(FROM Instrument TO Instrument)",
    # time axis
    "CREATE REL TABLE IF NOT EXISTS HAS_VERSION(FROM ObligationIdentity TO ObligationVersion)",
    "CREATE REL TABLE IF NOT EXISTS SUPERSEDES(FROM ObligationVersion TO ObligationVersion, supersession_type STRING)",
    "CREATE REL TABLE IF NOT EXISTS DEEMED_UNDER(FROM ObligationVersion TO ObligationVersion)",
    "CREATE REL TABLE IF NOT EXISTS AMENDED_BY(FROM Instrument TO Instrument)",
    # applicability + operations
    "CREATE REL TABLE IF NOT EXISTS APPLIES_TO(FROM ObligationVersion TO Participant)",
    "CREATE REL TABLE IF NOT EXISTS TOUCHES(FROM ObligationVersion TO Process)",
    "CREATE REL TABLE IF NOT EXISTS SATISFIES(FROM Evidence TO ObligationVersion)",
    "CREATE REL TABLE IF NOT EXISTS HAS_GAP(FROM Participant TO Gap)",
    "CREATE REL TABLE IF NOT EXISTS GAP_ON(FROM Gap TO ObligationVersion)",
    # decision records (SPEC Part 9)
    "CREATE REL TABLE IF NOT EXISTS DECIDES(FROM Participant TO Decision)",
    "CREATE REL TABLE IF NOT EXISTS MADE_UNDER(FROM Decision TO Policy)",
    "CREATE REL TABLE IF NOT EXISTS ANSWERS(FROM Decision TO ObligationVersion)",
    # audit chain
    "CREATE REL TABLE IF NOT EXISTS AUDIT_NEXT(FROM AuditEvent TO AuditEvent)",
]


def all_ddl() -> list[str]:
    """Every DDL statement, node tables first (relationships reference them)."""
    return NODE_TABLES + REL_TABLES
