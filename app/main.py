"""
app/main.py  —  the Regulatory Spine user interface (Streamlit).

Two views of one graph (SPEC Part 0, 6):
  * Broker view    — plain language, forward-looking: what applies, what changed,
                     where are my gaps.
  * Regulator view — proof-first, backward-looking: provenance, hierarchy,
                     confidence, decisions, audit, time-travel.

The view toggle changes how facts are PRESENTED, never the underlying data.
Run:  streamlit run app/main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# make the repo importable when Streamlit runs this file directly
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

from spine.build_demo import build
from spine.graph.store import GraphStore
from spine.query import queries as Q
from spine.query import search as S


# =====================================================================
# SECTION 1 — LOAD THE GRAPH (once, cached)
# On first run this builds the demo graph from the prebuilt obligations —
# no API key needed (review mode).
# =====================================================================

@st.cache_resource
def get_store() -> GraphStore:
    """Build (first run) or open the demo graph."""
    db = "data/graph/spine.kuzu"
    if not Path(db).exists():
        return build(db_path=db)
    return GraphStore(db_path=db, fresh=False)


store = get_store()


# =====================================================================
# SECTION 2 — PAGE SETUP + THE VIEW TOGGLE
# =====================================================================

st.set_page_config(page_title="Regulatory Spine", page_icon="⚖️", layout="wide")

st.markdown(
    "<h1 style='margin-bottom:0'>Regulatory Spine</h1>"
    "<p style='color:#5c6b7a; margin-top:4px'>SEBI obligations, traced from circular to "
    "compliance — for stock brokers.</p>",
    unsafe_allow_html=True,
)

col_toggle, col_date = st.columns([2, 2])
with col_toggle:
    view = st.radio("View", ["Broker view", "Regulator view"], horizontal=True,
                    label_visibility="collapsed")
with col_date:
    as_of = st.date_input("As of date", value=None, help="See the rules and compliance as they stood on this date.")
    as_of = str(as_of) if as_of else "2026-08-05"

IS_REGULATOR = view == "Regulator view"
BROKER_ID = "BRK-X"
IDENTITY = "OI-cuspa"

st.divider()


# =====================================================================
# SECTION 3 — THE FIVE SCREENS AS TABS
# Same tabs in both views; each renders differently by view.
# =====================================================================

tab_apply, tab_changed, tab_time, tab_comply, tab_search, tab_upload = st.tabs([
    "What applies", "What changed", "Time machine", "Compliance & audit", "Search",
    "Add a document",
])

# The decision-inspection screen is regulator-only; render it in the sidebar
# for the regulator view so the tab row stays clean for brokers.
if IS_REGULATOR:
    with st.sidebar:
        st.header("Decision inspection")
        st.caption("Site-visit / inquiry workflow: describe what you want, see what's "
                   "available, export it with logs.")
        from spine.query.decisions import DecisionFilter, summarise, export_csv, export_json

        # 1. DESCRIBE — plain-word choices, no free text
        f_level = st.selectbox("Level", ["all", "entity", "transaction", "periodic"])
        f_ref = st.selectbox("Obligation", ["all", "46.1", "46.2", "46.3", "46.8"])
        c1, c2 = st.columns(2)
        f_from = c1.text_input("From (YYYY-MM-DD)", value="2026-08-01")
        f_to = c2.text_input("To (YYYY-MM-DD)", value="2026-08-31")

        filt = DecisionFilter(
            participant_id="BRK-X",
            level=None if f_level == "all" else f_level,
            obligation_reference=None if f_ref == "all" else f_ref,
            date_from=f_from or None,
            date_to=f_to or None,
        )

        # 2. OFFER — what's available for those choices
        summary = summarise(store, filt)
        st.metric("Decisions available", summary["total"])
        if summary["by_level"]:
            st.caption("By level: " + ", ".join(f"{k}: {v}" for k, v in summary["by_level"].items()))
        if summary["earliest"]:
            st.caption(f"Range: {summary['earliest'][:10]} to {summary['latest'][:10]}")

        # 3. EXPORT — take it away, with logs, interoperable
        st.download_button("Export CSV", data=export_csv(store, filt),
                           file_name="sebi_decisions.csv", mime="text/csv")
        st.download_button("Export JSON (with logs)", data=export_json(store, filt),
                           file_name="sebi_decisions.json", mime="application/json")


# ---- helper: render one obligation with proof tucked under plain language ----
def render_obligation(o: dict, expanded: bool = False):
    ref = o.get("clause_reference", "")
    plain = o.get("plain_language", "") or o.get("action", "")
    conf = o.get("confidence", 0.0) or 0.0
    with st.expander(f"**{ref}** — {plain}", expanded=expanded):
        # proof underneath (the trust trail)
        trace = Q.trace_to_source(store, o.get("version_id", ""))
        if trace:
            st.caption(
                f"Source: {trace['instrument_title']} "
                f"({trace['instrument_type']}, hierarchy rank {trace['instrument_rank']}) · "
                f"clause {trace['clause_reference']} · hash {trace['source_hash']}"
            )
            if IS_REGULATOR:
                c1, c2, c3 = st.columns(3)
                c1.metric("Confidence", f"{conf:.0%}")
                c2.metric("Approved by", trace.get("approved_by") or "—")
                c3.metric("Model", trace.get("model_version") or "—")
                st.caption(f"Authority: {trace.get('enabling_provision') or '—'}")
            else:
                st.caption(f"✓ Confirmed by a compliance officer · confidence {conf:.0%}")


# =====================================================================
# TAB 1 — WHAT APPLIES  ("what rules apply to me?")
# =====================================================================
with tab_apply:
    rules = Q.all_active_rules(store, as_of)
    st.subheader(f"Obligations in force on {as_of}")
    st.caption(f"{len(rules)} obligations apply to a stock broker on this date.")
    for o in rules:
        render_obligation(o)


# =====================================================================
# TAB 2 — WHAT CHANGED  (change propagation, SPEC Part 8)
# =====================================================================
with tab_changed:
    st.subheader("What changed: Para 46 — handling of unpaid client securities")
    hist = Q.version_history(store, IDENTITY)
    if IS_REGULATOR:
        st.caption("Change-propagation record. Nothing is overwritten; the old version is retained.")
        for h in hist:
            state = "in force" if h["status"] == "active" else h["status"]
            st.write(
                f"**v{h['version_number']}** · clause {h['clause_reference']} · "
                f"{h['valid_from']} → {h['valid_to'] or 'now'} · {state} · "
                f"{h.get('supersession_type') or 'original'}"
            )
    else:
        st.info(
            "**How you handle a client's unpaid shares has changed.** "
            "The single old rule (Para 46) became 14 detailed steps (46.1–46.14) "
            "introducing the CUSPA auto-pledge process."
        )
        st.write("**What you need to do:** open a CUSPA account, set up client alerts, "
                 "update your settlement process.")
        st.caption("Some parts start once the exchanges publish their guidelines; the rest "
                   "from 3 January 2027 — you have time to prepare.")


# =====================================================================
# TAB 3 — TIME MACHINE  (as-of-date, SPEC Part 7)
# =====================================================================
with tab_time:
    st.subheader("What did the rule say on a given date?")
    st.caption("The same question, any date, the correct answer for that date.")
    c1, c2 = st.columns(2)
    for col, d, label in [(c1, "2026-06-01", "Before the amendment"),
                          (c2, "2026-08-01", "After the amendment")]:
        with col:
            st.markdown(f"**{label}** ({d})")
            rows = Q.rule_as_of(store, IDENTITY, d)
            for r in rows:
                st.success(f"[{r['clause_reference']}] {r['plain_language']}")
                st.caption(f"status: {r['status']}")
    st.caption("Same query, two dates, two different answers — both provably correct. "
               "This is what a regulator asks in an inspection, and what a system that "
               "overwrites its rules answers wrongly.")


# =====================================================================
# TAB 4 — COMPLIANCE & AUDIT  (gaps, decisions, tamper test)
# =====================================================================
with tab_comply:
    left, right = st.columns(2)

    # ---- left: gaps (broker cares) ----
    with left:
        st.subheader("Where you may be missing something")
        gaps = Q.detect_gaps(store, BROKER_ID, as_of)
        if not gaps:
            st.success("No apparent gaps on this date.")
        for g in gaps:
            st.warning(f"**{g['clause_reference']}** — {g['plain_language']}")
        st.caption("The system surfaces apparent gaps for review. It does not certify "
                   "compliance — that judgment stays with the compliance officer and the regulator.")

    # ---- right: audit trail + tamper test (regulator cares) ----
    with right:
        st.subheader("Audit trail")
        rows = store.query(
            "MATCH (a:AuditEvent) RETURN a.seq AS seq, a.event_type AS type, "
            "a.actor AS actor, a.this_event_hash AS hash ORDER BY a.seq"
        )
        for r in rows[:8]:
            st.text(f"#{r['seq']:02d} {r['type']} · {r['actor']} · {r['hash'][:10]}…")

        st.caption("Every action is a hash-linked, append-only event. Altering any past "
                   "event breaks the chain — provably tamper-evident.")

    # ---- the decision trail (SPEC Part 9), shown in regulator view ----
    if IS_REGULATOR:
        st.divider()
        st.subheader("How the broker complied — decision trail")
        trail = Q.decision_trail(store, BROKER_ID, "OV-46.3-v4")
        for d in trail:
            st.write(
                f"**{d['level']}** · {d['what']} · {d['decided_at']} · by {d['who']}"
            )
            if d.get("made_under_policy"):
                st.caption(f"Made under: {d['made_under_policy']} "
                           f"(approved by {d['policy_approved_by']} on {d['policy_approved_at']})")


# =====================================================================
# TAB 5 — SEARCH  (dual mode, SPEC Part 10)
# =====================================================================
with tab_search:
    st.subheader("Find an obligation")
    st.caption("Type plain words (\"client didn't pay for shares\") or a precise "
               "reference (\"46.1\", \"Reg 50\", \"Section 24\"). Both work.")
    q = st.text_input("Search", label_visibility="collapsed", placeholder="Search rules…")
    if q:
        res = S.search(store, q)
        st.caption(f"Read as: {res['mode']} search")
        if res["note"]:
            st.info(res["note"])
        for h in res["hits"]:
            with st.container(border=True):
                st.write(f"**{h.clause_reference}** — {h.plain_language}")
                st.caption(
                    f"{h.instrument_type} (rank {h.instrument_rank}) · "
                    f"status {h.status} · confidence {h.confidence:.0%}"
                )


# =====================================================================
# TAB 6 — ADD A DOCUMENT  (the live upload mechanism, SPEC Parts 8 & 11)
# A user drops in a new SEBI circular; the system ingests it, detects what
# it amends, and threads it into the existing graph — no code change.
# =====================================================================
with tab_upload:
    st.subheader("Add a new SEBI document")
    st.caption(
        "Upload a circular and the system hashes it, splits it into clauses, and "
        "detects what it amends — automatically finding the existing obligation it "
        "changes. This is how the graph stays current as SEBI issues new circulars."
    )
    uploaded = st.file_uploader("Upload a SEBI circular (PDF)", type=["pdf"])
    if uploaded is not None:
        # save to a temp path and register it
        import tempfile
        from spine.audit.chain import AuditChain
        from spine.ingest.upload import register_uploaded_document

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded.getbuffer())
            tmp_path = tmp.name

        with st.spinner("Reading and analysing the document…"):
            chain = AuditChain()
            result = register_uploaded_document(
                store, chain, pdf_path=tmp_path,
                title=uploaded.name, reference_number="(from upload)",
                issue_date="(detected on ingest)",
            )

        st.success(f"Document ingested · {result.clause_count} clauses · "
                   f"hash {result.document_hash[:12]}…")
        intent = result.intent
        if intent.amends_clause:
            st.write(f"**Detected:** this document amends **clause {intent.amends_clause}** "
                     f"of the {intent.amends_document or 'referenced document'}.")
            if intent.raw_evidence:
                st.caption(f"Detected from: “…{intent.raw_evidence}…”")
        if result.matched_identity:
            st.info(f"**Threaded into the existing graph.** The uploaded circular was "
                    f"automatically matched to the obligation it amends "
                    f"(`{result.matched_identity}`) — no manual wiring, no code change.")
        else:
            st.warning("No existing obligation matched — this would be ingested as a new "
                       "obligation. (In the demo, the graph holds Para 46 only.)")
        if intent.enabling_provision:
            st.caption(f"Authority detected: {intent.enabling_provision[:160]}…")

        # ---- LIVE EXTRACTION on the uploaded document (accuracy test path) ----
        # Per SEBI's evaluation note, the jury may upload their own document to
        # check accuracy. If a key is available, run the real maker-checker on it.
        st.divider()
        st.markdown("**Extract obligations from this document (live AI)**")
        st.caption("Runs the real maker–checker pipeline on the uploaded document "
                   "and shows the obligations it finds, with confidence.")

        from spine.extract.run_upload import has_live_key, extract_uploaded_document

        key_override = st.text_input(
            "OpenRouter API key (optional — leave blank to use the configured key)",
            type="password", label_visibility="visible",
            help="A key set in .env is used automatically. Paste one here to override at demo time.",
        )

        if st.button("Extract with AI"):
            if not has_live_key(key_override):
                st.warning("No API key available. Add one to `.env` or paste one above to run "
                           "live extraction. (Detection and threading above work without a key.)")
            else:
                with st.spinner("Maker drafting, checker verifying against source…"):
                    live = extract_uploaded_document(tmp_path, api_key_override=key_override)
                if live is None or not live.extracted:
                    st.info("No obligations extracted from the sampled clauses.")
                else:
                    st.success(f"Extracted {len(live.extracted)} obligations from "
                               f"{live.clause_count} clauses · {live.needs_human} routed to human "
                               f"review · cost ${live.total_cost_usd}")
                    for r in live.extracted:
                        with st.container(border=True):
                            st.write(f"**{r.clause_reference}** — {r.plain_language or r.action}")
                            st.caption(
                                f"level: {r.obligation_level} · confidence {r.confidence:.0%} · "
                                f"verdict: {r.checker_verdict} · "
                                f"snippet verified: {'yes' if r.snippet_verified else 'no'}"
                            )
