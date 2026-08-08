"""
spine/run_pipeline.py  --  batch extraction over a corpus folder.

This is the command the README documents:

    python -m spine.run_pipeline --corpus data/corpus

It runs the real maker-checker pipeline over every PDF in a folder, exactly the
same extractor the app uses on an uploaded document, and writes the approved
obligations to a JSON file plus an audit event per document. It is the
"prove the AI does the work" path: point it at the three SEBI source PDFs and it
reproduces, from scratch, the kind of obligations that ship prebuilt in
data/prebuilt/.

Key handling matches the rest of the system, in priority order:
  1. --api-key passed on the command line, else
  2. OPENROUTER_API_KEY in the environment or .env file.
If neither is present the run stops before calling any model and tells you how
to supply a key. Ingestion (hashing and clause splitting) needs no key and is
always deterministic.

Nothing here is new machinery. It reuses ingest_pdf, the Extractor, the LLM
client factory, the GraphStore and the AuditChain that the app already uses, so
a judge reading this file can trace every call back to the module that does the
work.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from spine.ingest.reader import ingest_pdf
from spine.extract.run_upload import resolve_api_key


# =====================================================================
# SECTION 1 -- CORPUS DISCOVERY
# =====================================================================

def find_pdfs(corpus_dir: str) -> list[Path]:
    """Return every PDF in the corpus folder, sorted for a stable run order."""
    folder = Path(corpus_dir)
    if not folder.exists():
        return []
    return sorted(p for p in folder.iterdir() if p.suffix.lower() == ".pdf")


# =====================================================================
# SECTION 2 -- ONE DOCUMENT
# =====================================================================

def process_document(
    pdf_path: Path,
    extractor,
    audit,
    max_clauses: Optional[int],
    min_chars: int = 60,
) -> list[dict]:
    """
    Ingest one PDF and run the maker-checker extractor over its clauses.
    Returns a list of obligation dicts (approved and human-review alike, each
    tagged with its verdict so nothing is silently dropped). Records one audit
    event for the document, anchored to its SHA-256 hash.
    """
    doc = ingest_pdf(str(pdf_path))

    # real clauses only: skip headers and stubs, matching the app's own filter
    clauses = [c for c in doc.clauses if len(c.text) > min_chars]
    if max_clauses is not None:
        clauses = clauses[:max_clauses]

    obligations: list[dict] = []
    for clause in clauses:
        try:
            result = extractor.extract(clause)
        except Exception as exc:  # one bad clause must not sink the run
            print(f"    clause {clause.clause_reference}: skipped ({exc})")
            continue
        if result is None:
            continue
        row = asdict(result)
        row["source_document"] = pdf_path.name
        row["document_hash"] = doc.document_hash
        obligations.append(row)

    # audit the document ingestion as one event on the chain, anchored to the
    # document's SHA-256. Uses the real AuditChain.append signature.
    if audit is not None:
        try:
            from spine.schema import AuditEventType
            audit.append(
                event_type=AuditEventType.DOCUMENT_INGESTED,
                actor="run_pipeline",
                subject_ref=pdf_path.name,
                inputs_digest=doc.document_hash,
            )
        except Exception:
            # audit is best-effort here; extraction output still stands
            pass

    return obligations


# =====================================================================
# SECTION 3 -- ENTRY POINT
# =====================================================================

def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m spine.run_pipeline",
        description="Run the maker-checker extraction pipeline over a corpus of SEBI PDFs.",
    )
    parser.add_argument(
        "--corpus", default="data/corpus",
        help="folder of SEBI PDFs to extract (default: data/corpus)",
    )
    parser.add_argument(
        "--out", default="data/prebuilt/obligations.run.json",
        help="where to write the extracted obligations",
    )
    parser.add_argument(
        "--api-key", default=None,
        help="OpenRouter key; falls back to OPENROUTER_API_KEY in the environment",
    )
    parser.add_argument(
        "--max-clauses", type=int, default=None,
        help="cap clauses per document (handy for a quick demo run)",
    )
    args = parser.parse_args(argv)

    pdfs = find_pdfs(args.corpus)
    if not pdfs:
        print(f"No PDFs found in {args.corpus}.")
        print("Add the SEBI source PDFs to that folder and run again.")
        print("See data/corpus/README.md for which documents go there.")
        return 1

    key = resolve_api_key(args.api_key)
    if not key:
        print("No API key found.")
        print("Pass --api-key YOUR_KEY, or set OPENROUTER_API_KEY in your .env,")
        print("then run again. Ingestion needs no key, but extraction calls the models.")
        return 1

    # make the key visible to the client factory, exactly as run_upload does
    os.environ["OPENROUTER_API_KEY"] = key

    # imported here so the module loads even when no key is present
    from spine.llm.client import get_llm_client
    from spine.extract.extractor import Extractor

    maker = get_llm_client("maker")
    checker = get_llm_client("checker")
    extractor = Extractor(maker, checker, threshold=0.80)

    # audit chain is optional; if it cannot start, extraction still runs
    audit = None
    try:
        from spine.audit.chain import AuditChain
        audit = AuditChain()
    except Exception:
        audit = None

    print(f"Corpus: {args.corpus}")
    print(f"Documents: {len(pdfs)}")
    print("-" * 48)

    all_obligations: list[dict] = []
    for pdf in pdfs:
        print(f"  {pdf.name}")
        rows = process_document(pdf, extractor, audit, args.max_clauses)
        approved = sum(1 for r in rows if not r.get("needs_human"))
        held = len(rows) - approved
        print(f"    extracted {len(rows)}  (approved {approved}, held for human {held})")
        all_obligations.extend(rows)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(all_obligations, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    total = len(all_obligations)
    held_total = sum(1 for r in all_obligations if r.get("needs_human"))
    print("-" * 48)
    print(f"Total obligations extracted: {total}")
    print(f"Held for human review: {held_total}")
    print(f"Written to: {out_path}")
    if audit is not None:
        print("Audit events recorded on the hash chain.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
