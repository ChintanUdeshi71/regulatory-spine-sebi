"""
spine/graph/loader.py  —  build the graph from ingested documents.

Takes the output of ingestion + extraction and writes it into the graph:
instruments, clauses, obligation identities and versions, the supersession
links between versions, and an audit event for each step. This is the bridge
between "we read and extracted" and "it is queryable".

Kept separate from store.py so the mechanical insert helpers stay generic and
the domain wiring (which node links to which) lives in one readable place.
"""

from __future__ import annotations

from datetime import datetime, timezone

from spine.audit.chain import AuditChain
from spine.graph.store import GraphStore
from spine.schema import (
    AuditEventType, Clause, Edge, Instrument, ObligationIdentity,
    ObligationVersion, to_props,
)


def load_instrument(store: GraphStore, chain: AuditChain, inst: Instrument) -> None:
    """Insert one instrument node and log the ingestion audit event."""
    store.insert_node("Instrument", inst)
    chain.append(AuditEventType.DOCUMENT_INGESTED, actor="system",
                 subject_ref=inst.instrument_id, inputs_digest=inst.document_hash)


def load_obligation_version(
    store: GraphStore,
    chain: AuditChain,
    identity: ObligationIdentity,
    version: ObligationVersion,
    create_identity: bool = True,
) -> None:
    """
    Insert an obligation version, its identity (if new), and the HAS_VERSION
    link. Logs extract + approve audit events. The identity is the stable
    thread; multiple versions attach to it over time.
    """
    if create_identity:
        # identities are inserted once; ignore duplicates quietly
        try:
            store.insert_node("ObligationIdentity", identity)
        except Exception:
            pass

    store.insert_node("ObligationVersion", version)
    store.insert_edge("HAS_VERSION",
                      "ObligationIdentity", "obligation_identity_id", identity.obligation_identity_id,
                      "ObligationVersion", "version_id", version.version_id)

    # audit: extracted, then (if approved) approved
    chain.append(AuditEventType.OBLIGATION_EXTRACTED,
                 actor=version.model_version or "maker-checker",
                 subject_ref=version.version_id)
    if version.approval_signature:
        chain.append(AuditEventType.OBLIGATION_APPROVED,
                     actor=version.approval_signature,
                     subject_ref=version.version_id)


def link_supersession(
    store: GraphStore,
    chain: AuditChain,
    new_version_id: str,
    old_version_id: str,
    supersession_type: str,
) -> None:
    """Create the SUPERSEDES edge (new -> old) and log it."""
    store.insert_edge("SUPERSEDES",
                      "ObligationVersion", "version_id", new_version_id,
                      "ObligationVersion", "version_id", old_version_id,
                      {"supersession_type": supersession_type})
    chain.append(AuditEventType.VERSION_SUPERSEDED, actor="system",
                 subject_ref=f"{new_version_id} supersedes {old_version_id}")


def persist_audit_chain(store: GraphStore, chain: AuditChain) -> None:
    """Write the audit events into the graph as chained nodes."""
    prev = None
    for e in chain.events:
        try:
            store.insert_node("AuditEvent", e)
        except Exception:
            continue
        if prev:
            store.insert_edge("AUDIT_NEXT", "AuditEvent", "event_id", prev,
                              "AuditEvent", "event_id", e.event_id)
        prev = e.event_id
