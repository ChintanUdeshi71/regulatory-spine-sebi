"""
spine/extract/run_upload.py  —  live extraction for an uploaded document.

This is the path exercised when a JURY uploads their own SEBI document to test
accuracy on unseen text (per SEBI's evaluation note). It runs the real
maker-checker pipeline on the uploaded document's clauses and threads the
results into the graph.

Key handling supports two sources, in priority order:
  1. an explicit key passed in (the in-app override field), else
  2. the OPENROUTER_API_KEY in the .env file.
If neither is present, extraction is skipped and the caller shows the detected
clauses for a human — graceful degradation, never a crash.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from spine.audit.chain import AuditChain
from spine.graph.store import GraphStore
from spine.ingest.reader import ingest_pdf
from spine.schema import (
    AuditEventType, ObligationIdentity, ObligationVersion,
)


# =====================================================================
# SECTION 1 — KEY RESOLUTION  (in-app override, else .env)
# =====================================================================

def resolve_api_key(override: Optional[str] = None) -> Optional[str]:
    """
    Return the OpenRouter key to use: the in-app override if given, otherwise
    whatever is in the environment / .env. Returns None if neither exists.
    """
    if override and override.strip():
        return override.strip()
    return os.environ.get("OPENROUTER_API_KEY") or None


def has_live_key(override: Optional[str] = None) -> bool:
    """True if a usable key is available (so the UI can decide live vs review)."""
    return resolve_api_key(override) is not None


# =====================================================================
# SECTION 2 — LIVE EXTRACTION OF AN UPLOADED DOCUMENT
# =====================================================================

@dataclass
class LiveExtractionResult:
    clause_count: int
    extracted: list          # list of ExtractionResult
    needs_human: int         # how many were routed to human review
    total_cost_usd: float


def extract_uploaded_document(
    pdf_path: str,
    api_key_override: Optional[str] = None,
    max_clauses: int = 8,
) -> Optional[LiveExtractionResult]:
    """
    Run the real maker-checker pipeline on an uploaded document. Returns None if
    no key is available (caller then shows clauses for manual review).

    max_clauses caps how many clauses we extract in a live demo, so the jury
    sees results in seconds rather than waiting on a 400-page document.
    """
    key = resolve_api_key(api_key_override)
    if not key:
        return None  # no key -> caller falls back to detection-only

    # make the key available to the client factory for this run
    os.environ["OPENROUTER_API_KEY"] = key

    # imported here so the app can load without a key present
    from spine.llm.client import get_llm_client
    from spine.extract.extractor import Extractor

    maker = get_llm_client("maker")
    checker = get_llm_client("checker")
    extractor = Extractor(maker, checker, threshold=0.80)

    doc = ingest_pdf(pdf_path)
    # focus on numbered clauses with real content
    clauses = [c for c in doc.clauses if len(c.text) > 60][:max_clauses]

    results = []
    for clause in clauses:
        try:
            r = extractor.extract(clause)
        except Exception:
            # a single clause failing must not break the whole demo
            r = None
        if r is not None:
            results.append(r)

    return LiveExtractionResult(
        clause_count=len(clauses),
        extracted=results,
        needs_human=sum(1 for r in results if r.needs_human),
        total_cost_usd=round(sum(r.cost_usd for r in results), 5),
    )
