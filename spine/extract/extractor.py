"""
spine/extract/extractor.py  —  turn a clause into a verified obligation.

This is Plane 2 of the system (SPEC Part 2): the ONLY place AI operates. It
reuses the RegLens maker-checker pattern:

  1. MAKER   — a cheaper model reads one clause and drafts a structured
               obligation (who, what, condition, level, evidence, ...).
  2. LOCAL   — a deterministic check confirms the maker's verbatim snippet
     SNIPPET   actually appears in the source clause. This catches
     CHECK     hallucinated quotes for free, before any second model call.
  3. CHECKER — a stronger, independent model verifies the drafted obligation
               against the source text and returns a confidence and verdict.

HOW CONFIDENCE IS DETERMINED (this is the part the docs must also explain):
  * the maker self-reports a draft confidence;
  * the local snippet check can veto it entirely (quote not found -> rejected);
  * the checker independently re-scores against source and can raise or lower it;
  * the final confidence is the checker's, gated by the local check.
  Anything below the threshold in config/settings.yaml is NOT auto-approved —
  it is held for a human (the human-in-the-loop gate, SPEC Part 6).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from spine.ingest.reader import ClauseChunk


# =====================================================================
# SECTION 1 — WHAT THE EXTRACTOR PRODUCES
# =====================================================================

@dataclass
class ExtractionResult:
    """One drafted-and-checked obligation, with its full assurance trail."""
    # the obligation content the maker proposed
    obligated_party: str
    action: str
    obligation_level: str
    plain_language: str
    condition: Optional[str] = None
    deadline: Optional[str] = None
    evidence_type: Optional[str] = None
    obligation_type: str = "operational"

    # provenance (carried straight from the source clause)
    clause_reference: str = ""
    verbatim_snippet: str = ""

    # assurance (how much to trust this extraction)
    confidence: float = 0.0
    snippet_verified: bool = False        # did the quote really appear in source?
    checker_verdict: str = ""             # pass / revised / needs_human
    maker_model: str = ""
    checker_model: str = ""
    decision_history: str = ""            # JSON of the maker/checker exchange
    maker_cost_usd: float = 0.0
    checker_cost_usd: float = 0.0

    @property
    def cost_usd(self) -> float:
        return round(self.maker_cost_usd + self.checker_cost_usd, 6)

    @property
    def needs_human(self) -> bool:
        """True if this must go to the human review queue rather than auto-approve."""
        return self.checker_verdict == "needs_human" or not self.snippet_verified


# =====================================================================
# SECTION 2 — THE LOCAL SNIPPET CHECK  (free, deterministic anti-hallucination)
# Borrowed from RegLens verify_snippet_locally: before trusting any model,
# confirm the quoted text actually exists in the clause it claims to cite.
# =====================================================================

def verify_snippet_locally(snippet: str, source_text: str) -> bool:
    """
    Return True if `snippet` genuinely appears in `source_text`, allowing for
    whitespace differences. A failure here means the maker invented a quote,
    which vetoes the extraction regardless of what any model says.
    """
    if not snippet.strip():
        return False

    def normalise(s: str) -> str:
        # collapse all whitespace and lowercase, so formatting noise is ignored
        return re.sub(r"\s+", " ", s).strip().lower()

    return normalise(snippet) in normalise(source_text)


# =====================================================================
# SECTION 3 — PROMPTS
# Kept as clearly labelled constants so an inspector can read exactly what
# the models are asked. The controlled vocabulary (levels, types) is injected
# from config so prompts stay in step with the taxonomy.
# =====================================================================

MAKER_SYSTEM = """You extract a single regulatory obligation from one SEBI clause.
Return ONLY minified JSON, no prose. Use these exact keys:
{"obligated_party","action","condition","deadline","obligation_level",
 "evidence_type","obligation_type","plain_language","verbatim_snippet","confidence"}
Rules:
- obligation_level is one of: entity, transaction, periodic.
- verbatim_snippet must be an EXACT quote from the clause (used to verify you).
- plain_language: one sentence a non-lawyer broker would understand.
- confidence: your own 0.0-1.0 estimate that this obligation is correctly read.
- if the clause states no obligation, return {"none": true}."""

CHECKER_SYSTEM = """You verify a proposed obligation against the SEBI clause it came from.
Return ONLY minified JSON with keys:
{"snippet_grounded","level_correct","action_faithful","confidence","verdict"}
- snippet_grounded: is the quoted snippet actually in the clause? true/false
- level_correct / action_faithful: booleans.
- confidence: your independent 0.0-1.0 score.
- verdict: "pass" if faithful, "revised" if minor fix needed, "needs_human" if unsure."""


def _maker_prompt(clause: ClauseChunk) -> str:
    return f"Clause {clause.clause_reference}:\n{clause.text}"


def _checker_prompt(clause: ClauseChunk, draft: dict) -> str:
    return (
        f"Clause {clause.clause_reference}:\n{clause.text}\n\n"
        f"Proposed obligation:\n{json.dumps(draft)}"
    )


# =====================================================================
# SECTION 4 — JSON PARSING (robust, like RegLens)
# Models sometimes wrap JSON in prose or code fences; strip and parse safely.
# =====================================================================

def _parse_json(text: str) -> Optional[dict]:
    """Pull a JSON object out of a model reply, tolerating fences/prose."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    # find the outermost {...}
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None


# =====================================================================
# SECTION 5 — THE EXTRACTOR
# Ties the three steps together. Takes maker/checker clients (from
# spine.llm) so it is testable with stubs and runs live with real models.
# =====================================================================

class Extractor:
    """Runs maker -> local check -> checker for one clause."""

    def __init__(self, maker_client, checker_client, threshold: float = 0.80):
        self._maker = maker_client
        self._checker = checker_client
        self._threshold = threshold

    def extract(self, clause: ClauseChunk) -> Optional[ExtractionResult]:
        """
        Extract one obligation from one clause. Returns None if the clause
        states no obligation. Otherwise returns a fully-scored ExtractionResult.
        """
        # --- STEP 1: maker drafts ---
        maker_out = self._maker.complete(_maker_prompt(clause), system=MAKER_SYSTEM)
        draft = _parse_json(maker_out["text"])
        if not draft or draft.get("none"):
            return None  # no obligation in this clause

        # --- STEP 2: local snippet check (free veto) ---
        snippet = draft.get("verbatim_snippet", "")
        snippet_ok = verify_snippet_locally(snippet, clause.text)

        # --- STEP 3: checker verifies against source ---
        checker_out = self._checker.complete(
            _checker_prompt(clause, draft), system=CHECKER_SYSTEM
        )
        verdict_json = _parse_json(checker_out["text"]) or {}

        # --- combine into a final confidence + verdict ---
        # the checker's score is authoritative, but the local check can veto
        checker_conf = float(verdict_json.get("confidence", 0.0))
        final_conf = checker_conf if snippet_ok else 0.0
        verdict = verdict_json.get("verdict", "needs_human")
        if not snippet_ok:
            verdict = "needs_human"           # invented quote -> always human
        elif final_conf < self._threshold:
            verdict = "needs_human"           # low confidence -> human

        return ExtractionResult(
            obligated_party=draft.get("obligated_party", ""),
            action=draft.get("action", ""),
            obligation_level=draft.get("obligation_level", "entity"),
            plain_language=draft.get("plain_language", ""),
            condition=draft.get("condition"),
            deadline=draft.get("deadline"),
            evidence_type=draft.get("evidence_type"),
            obligation_type=draft.get("obligation_type", "operational"),
            clause_reference=clause.clause_reference,
            verbatim_snippet=snippet,
            confidence=round(final_conf, 3),
            snippet_verified=snippet_ok,
            checker_verdict=verdict,
            maker_model=maker_out.get("model", ""),
            checker_model=checker_out.get("model", ""),
            decision_history=json.dumps({"maker": draft, "checker": verdict_json}),
            maker_cost_usd=_cost(maker_out),
            checker_cost_usd=_cost(checker_out),
        )


# =====================================================================
# SECTION 6 — COST METERING  (feeds the live cost figure, SPEC efficiency)
# =====================================================================

# Rough per-token prices (USD per token). Adjust to the live OpenRouter rate.
_PRICE_PER_TOKEN = 0.0000005  # placeholder; real rate read from usage if provided


def _cost(model_out: dict) -> float:
    """Estimate the USD cost of one model call from its token usage."""
    prompt = model_out.get("prompt_tokens", 0) or 0
    completion = model_out.get("completion_tokens", 0) or 0
    # if the client already computed a cost, prefer it
    if "cost_usd" in model_out:
        return float(model_out["cost_usd"])
    return round((prompt + completion) * _PRICE_PER_TOKEN, 6)
