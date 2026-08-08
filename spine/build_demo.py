"""
spine/build_demo.py  —  build the demo graph from prebuilt data.

Loads data/prebuilt/obligations.json (the real, hand-verified Para 46
obligations that ship in the repo) into a fresh graph, then adds ONE simulated
broker with some evidence, decisions, and a deliberate gap — so the compliance
and audit screens have something real to show.

Run automatically by the app on first launch (review mode, no key needed).
"""

from __future__ import annotations

import json
from pathlib import Path

from spine.audit.chain import AuditChain
from spine.graph.loader import (
    link_supersession, load_instrument, load_obligation_version, persist_audit_chain,
)
from spine.graph.store import GraphStore
from spine.schema import (
    AuditEventType, Decision, Evidence, Gap, Instrument, ObligationIdentity,
    ObligationVersion, Participant, Policy,
)

PREBUILT = Path("data/prebuilt/obligations.json")


def _instrument(d: dict) -> Instrument:
    return Instrument(
        instrument_id=d["id"], instrument_type=d["type"], instrument_branch=d["branch"],
        rank=d["rank"], title=d["title"], reference_number=d["ref"],
        issue_date=d["issue_date"], document_hash=d["hash"],
        enabling_provision=d.get("enabling_provision"),
    )


def build(db_path: str = "data/graph/spine.kuzu") -> GraphStore:
    """Build the full demo graph and return the open store."""
    data = json.loads(PREBUILT.read_text())
    g = GraphStore(db_path=db_path, fresh=True)
    g.build_schema()
    chain = AuditChain()

    # --- 1. instruments (SPEC Part 1) ---
    for key in ("regulation", "master_circular", "amendment"):
        load_instrument(g, chain, _instrument(data["corpus"][key]))
    mc_hash = data["corpus"]["master_circular"]["hash"]
    amd = data["corpus"]["amendment"]

    # --- 2. the old Para 46 (one identity, version 1) ---
    ident = ObligationIdentity(obligation_identity_id="OI-cuspa",
                               short_name="unpaid-securities-cuspa",
                               participant_category="stock_broker")
    ov = data["old_version"]
    v1 = ObligationVersion(
        version_id="OV-46-v1", obligation_identity_id="OI-cuspa", version_number=1,
        valid_from="2019-06-20", valid_from_state="resolved", valid_from_condition=None,
        trigger_status="na", valid_to="2026-07-02", status="superseded",
        recorded_at="2025-06-17", source_instrument_id="MC-SB-2025", instrument_rank=5,
        instrument_branch="normative", enabling_provision=None, clause_reference=ov["clause"],
        obligation_level=ov["level"], action=ov["action"], plain_language=ov["plain"],
        verbatim_snippet=ov["snippet"], source_document_hash=mc_hash, confidence=ov["confidence"],
    )
    load_obligation_version(g, chain, ident, v1)

    # --- 3. the new Para 46.x obligations (version 2+, from the amendment) ---
    first_new_id = None
    for i, o in enumerate(data["obligations"], start=2):
        # effective-date state: 46.1-46.11 conditional, others relative
        clause = o["clause"]
        if clause in ("46.1","46.2","46.3","46.8","46.10","46.11"):
            vstate, vcond, vfrom = "conditional_pending", "three months after exchanges issue operational guidelines", "2026-07-03"
        else:
            vstate, vcond, vfrom = "relative_unresolved", "six months from issuance", "2027-01-03"
        vid = f"OV-{clause}-v{i}"
        if first_new_id is None:
            first_new_id = vid
        v = ObligationVersion(
            version_id=vid, obligation_identity_id="OI-cuspa", version_number=i,
            valid_from=vfrom, valid_from_state=vstate, valid_from_condition=vcond,
            trigger_status="pending", valid_to=None, status="active", recorded_at="2026-07-03",
            source_instrument_id="CIR-CUSPA", instrument_rank=6, instrument_branch="normative",
            enabling_provision=amd["enabling_provision"], clause_reference=clause,
            obligation_level=o["level"], action=o["action"], condition=o.get("condition"),
            evidence_type=o["evidence"], plain_language=o["plain"], verbatim_snippet=o["snippet"],
            source_document_hash=amd["hash"], supersession_type="split", supersession_level="sub_paragraph",
            participant_category="stock_broker", applicable_segment="cash",
            confidence=o["confidence"], model_version="deepseek+claude",
            approval_signature="CO-014", approved_at="2026-07-03",
        )
        load_obligation_version(g, chain, ident, v, create_identity=False)
        link_supersession(g, chain, vid, "OV-46-v1", "split")

    # --- 4. a simulated broker, with a policy, evidence, a decision, and a gap ---
    broker = Participant(participant_id="BRK-X", name="Demo Securities Pvt Ltd",
                         participant_category="stock_broker", sub_category="trading_member",
                         segments="cash,equity_derivatives")
    g.insert_node("Participant", broker)

    policy = Policy(policy_id="POL-unpaid-v3", participant_id="BRK-X",
                    name="Unpaid Securities Handling Policy v3",
                    approved_by="Chief Compliance Officer (CO-014)", approved_at="2026-07-10",
                    document_hash="3ac1f0")
    g.insert_node("Policy", policy)

    # entity-level compliance: the broker HAS the policy (evidence satisfies 46.3)
    ev1 = Evidence(evidence_id="EV-policy", evidence_type="written unpaid-securities policy",
                   participant_id="BRK-X", submitted_at="2026-07-12T10:04:00+05:30",
                   submitted_by="CO-014", covering_ref="entity-state", artifact_hash="3ac1f0")
    g.insert_node("Evidence", ev1)
    g.insert_edge("SATISFIES", "Evidence", "evidence_id", "EV-policy",
                  "ObligationVersion", "version_id", "OV-46.3-v4")

    # a logged decision (SPEC Part 9): the entity-level setup, made under the approved policy
    dec1 = Decision(decision_id="DEC-entity", participant_id="BRK-X",
                    obligation_version_id="OV-46.3-v4", level="entity",
                    what="CUSPA account opened and written policy adopted",
                    decided_at="2026-07-12T10:04:00+05:30",
                    who="Chief Compliance Officer (CO-014)",
                    made_under_policy_id="POL-unpaid-v3", evidence_ref="EV-policy")
    g.insert_node("Decision", dec1)
    g.insert_edge("DECIDES", "Participant", "participant_id", "BRK-X",
                  "Decision", "decision_id", "DEC-entity")
    g.insert_edge("MADE_UNDER", "Decision", "decision_id", "DEC-entity",
                  "Policy", "policy_id", "POL-unpaid-v3")
    chain.append(AuditEventType.DECISION_RECORDED, actor="CO-014", subject_ref="DEC-entity")

    # More decisions across levels and dates, so the regulator's filter-and-export
    # workflow (SPEC Part 9) has a realistic dataset to inspect. Each is a real
    # compliance action a broker would log against a Para 46 obligation.
    more_decisions = [
        # transaction-level decisions on specific unpaid pay-outs, across August
        ("DEC-txn-01", "OV-46.1-v2", "transaction",
         "Auto-pledge created to CUSPA for client C-1180 unpaid pay-out; client notified",
         "2026-08-03T15:20:00+05:30", "Settlement system under dealer D-04"),
        ("DEC-txn-02", "OV-46.2-v3", "transaction",
         "Email + SMS sent to client C-1180 on funds obligation and TM right to sell",
         "2026-08-03T15:22:00+05:30", "Settlement system under dealer D-04"),
        ("DEC-txn-03", "OV-46.8-v5", "transaction",
         "Pledge invoked and unpaid securities liquidated for client C-0902 after notice",
         "2026-08-11T11:05:00+05:30", "Risk desk under dealer D-09"),
        # periodic-level decision
        ("DEC-per-01", "OV-46.3-v4", "periodic",
         "Quarterly review of unpaid-securities handling completed, no exceptions",
         "2026-08-31T16:40:00+05:30", "Compliance officer CO-014, reviewed by CCO"),
    ]
    for did, ovid, lvl, what, when, who in more_decisions:
        dec = Decision(decision_id=did, participant_id="BRK-X", obligation_version_id=ovid,
                       level=lvl, what=what, decided_at=when, who=who,
                       made_under_policy_id="POL-unpaid-v3")
        g.insert_node("Decision", dec)
        g.insert_edge("DECIDES", "Participant", "participant_id", "BRK-X",
                      "Decision", "decision_id", did)
        g.insert_edge("MADE_UNDER", "Decision", "decision_id", did,
                      "Policy", "policy_id", "POL-unpaid-v3")
        chain.append(AuditEventType.DECISION_RECORDED, actor=who, subject_ref=did)

    # a DELIBERATE GAP: obligation 46.1 (auto-pledge) has NO satisfying evidence
    # for a specific unpaid pay-out — this is what the compliance screen flags.
    gap = Gap(gap_id="GAP-46.1", obligation_version_id="OV-46.1-v2", participant_id="BRK-X",
              level="transaction", severity="high", detected_at="2026-08-05T17:00:00+05:30",
              detected_basis="unpaid pay-out for client C-2291 has no CUSPA pledge",
              state="open")
    g.insert_node("Gap", gap)
    g.insert_edge("HAS_GAP", "Participant", "participant_id", "BRK-X", "Gap", "gap_id", "GAP-46.1")
    g.insert_edge("GAP_ON", "Gap", "gap_id", "GAP-46.1", "ObligationVersion", "version_id", "OV-46.1-v2")
    chain.append(AuditEventType.GAP_DETECTED, actor="system", subject_ref="GAP-46.1")

    # --- 5. persist the audit chain into the graph ---
    persist_audit_chain(g, chain)

    return g


if __name__ == "__main__":
    store = build()
    print("Demo graph built at data/graph/spine.kuzu")
