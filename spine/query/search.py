"""
spine/query/search.py  —  finding obligations, for both users (SPEC Part 10).

One search that accepts EITHER a precise reference OR plain language, and
returns a rich result carrying, for every hit: the plain-language rule, the
source clause and document, the legal-instrument type and its hierarchy rank,
and the extraction confidence. That single signature is what concern #3 asked
for — source + hierarchy + confidence together.

Two modes, auto-detected so the user never chooses:
  * REFERENCE mode  — input looks like a citation ("46.1", "Reg 50",
    "Section 24"): exact match on structured references.
  * MEANING mode    — input is natural language ("client didn't pay"):
    keyword/meaning match over the obligation text and plain language.

For the demo the meaning match is keyword-based over the obligation fields,
which is fast and needs no embedding service. The design leaves room to swap
in the RegLens embedding approach for semantic matching without changing the
interface (SPEC Part 11, modularity).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from spine.graph.store import GraphStore


# =====================================================================
# SECTION 1 — THE RICH SEARCH RESULT  (concern #3)
# Everything a user (broker or regulator) needs to judge a hit at a glance.
# =====================================================================

@dataclass
class SearchHit:
    version_id: str
    clause_reference: str
    plain_language: str
    action: str
    # authority signature
    instrument_title: str
    instrument_type: str          # act / regulation / circular ...
    instrument_rank: int          # 1 (highest) .. 7
    # trust signature
    confidence: float
    status: str                   # active / superseded ...
    valid_from: Optional[str]


# =====================================================================
# SECTION 2 — MODE DETECTION
# Decide whether the query is a precise citation or natural language.
# =====================================================================

# Patterns that mean "this is a precise reference", e.g. 46.1, Reg 50,
# Regulation 17, Section 24, Para 46, s.11.
_REFERENCE_PATTERNS = [
    re.compile(r"^\s*\d{1,3}(\.\d{1,3})*\s*$"),            # 46 or 46.1
    re.compile(r"\b(reg|regulation)\.?\s*\d+", re.I),       # Reg 50
    re.compile(r"\b(sec|section|s)\.?\s*\d+", re.I),        # Section 24 / s.11
    re.compile(r"\b(para|paragraph)\.?\s*\d+", re.I),       # Para 46
]


def is_reference_query(text: str) -> bool:
    """True if the input looks like a legal citation rather than a phrase."""
    return any(p.search(text) for p in _REFERENCE_PATTERNS)


def _extract_number(text: str) -> str:
    """Pull the bare number from a citation, e.g. 'Reg 50' -> '50', '46.1' -> '46.1'."""
    m = re.search(r"\d{1,3}(\.\d{1,3})*", text)
    return m.group(0) if m else text.strip()


# =====================================================================
# SECTION 3 — THE SEARCH ITSELF
# =====================================================================

def _row_to_hit(r: dict) -> SearchHit:
    return SearchHit(
        version_id=r.get("version_id", ""),
        clause_reference=r.get("clause_reference", ""),
        plain_language=r.get("plain_language", "") or "",
        action=r.get("action", "") or "",
        instrument_title=r.get("instrument_title", "") or "",
        instrument_type=r.get("instrument_type", "") or "",
        instrument_rank=r.get("instrument_rank", 0) or 0,
        confidence=r.get("confidence", 0.0) or 0.0,
        status=r.get("status", "") or "",
        valid_from=r.get("valid_from"),
    )


_RETURN = """
    RETURN ov.version_id AS version_id,
           ov.clause_reference AS clause_reference,
           ov.plain_language AS plain_language,
           ov.action AS action,
           ov.instrument_rank AS instrument_rank,
           ov.status AS status,
           ov.valid_from AS valid_from,
           ov.confidence AS confidence,
           i.title AS instrument_title,
           i.instrument_type AS instrument_type
"""


def search(store: GraphStore, query_text: str, limit: int = 20) -> dict:
    """
    Run a search and return {'mode', 'hits', 'note'}. `mode` tells the UI
    which way the query was read; `note` carries any out-of-corpus message.
    """
    query_text = query_text.strip()
    if not query_text:
        return {"mode": "none", "hits": [], "note": "Type a rule reference or a plain-language question."}

    # --- REFERENCE MODE: exact clause match ---
    if is_reference_query(query_text):
        ref = _extract_number(query_text)
        rows = store.query(
            f"""
            MATCH (ov:ObligationVersion)
            WHERE ov.clause_reference = $ref OR ov.clause_reference STARTS WITH $refdot
            OPTIONAL MATCH (i:Instrument) WHERE i.instrument_id = ov.source_instrument_id
            {_RETURN}
            ORDER BY ov.clause_reference
            LIMIT $limit
            """,
            {"ref": ref, "refdot": ref + ".", "limit": limit},
        )
        note = ""
        if not rows:
            # honest out-of-corpus behaviour (SPEC Part 10)
            note = (f"No match for '{query_text}' in the loaded SEBI stock-broker corpus. "
                    f"Other corpora (e.g. Companies Act) are supported but not loaded in this demo.")
        return {"mode": "reference", "hits": [_row_to_hit(r) for r in rows], "note": note}

    # --- MEANING MODE: keyword match over the readable fields ---
    # split into words, match any, rank by how many matched
    words = [w.lower() for w in re.findall(r"[a-zA-Z]{3,}", query_text)]
    if not words:
        return {"mode": "meaning", "hits": [], "note": "Try a few descriptive words."}

    rows = store.query(
        f"""
        MATCH (ov:ObligationVersion)
        WITH ov,
             toLower(ov.plain_language + ' ' + ov.action + ' ' +
                     coalesce(ov.condition,'') + ' ' + coalesce(ov.evidence_type,'')) AS haystack
        WHERE {" OR ".join(f"haystack CONTAINS $w{i}" for i in range(len(words)))}
        OPTIONAL MATCH (i:Instrument) WHERE i.instrument_id = ov.source_instrument_id
        {_RETURN}
        LIMIT $limit
        """,
        {**{f"w{i}": w for i, w in enumerate(words)}, "limit": limit},
    )
    note = "" if rows else f"No obligation in the loaded corpus matched '{query_text}'."
    return {"mode": "meaning", "hits": [_row_to_hit(r) for r in rows], "note": note}
