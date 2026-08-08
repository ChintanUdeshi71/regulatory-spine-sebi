"""
spine/ingest/reader.py  —  read a SEBI PDF and split it into clauses.

This is Plane 1 of the system (SPEC Parts 0-1): deterministic ingestion, NO AI.
It does three things:
  1. hash the PDF at intake, so every downstream claim traces to a source that
     provably has not changed;
  2. extract the text;
  3. split the text into numbered clauses (46.1, 46.2, ...) which become the
     provenance anchors the extraction step maps obligations onto.

The clause-splitting borrows the "section chunk" idea from the RegLens
s3_read.py pipeline, simplified for SEBI's paragraph-numbered circulars.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pdfplumber


# =====================================================================
# SECTION 1 — DATA HELD ABOUT ONE INGESTED DOCUMENT
# =====================================================================

@dataclass
class ClauseChunk:
    """One numbered provision pulled from the PDF. The provenance anchor."""
    clause_reference: str      # "46.1"
    heading: Optional[str]     # the sub-heading above it, if any
    text: str                  # the verbatim clause text
    char_start: int            # offset in the full document text
    char_end: int


@dataclass
class IngestedDocument:
    """Everything ingestion produces for one PDF, before any AI touches it."""
    source_path: str
    document_hash: str         # SHA-256 taken at intake
    full_text: str
    clauses: list[ClauseChunk]


# =====================================================================
# SECTION 2 — HASHING  (the integrity anchor, SPEC Part 6)
# =====================================================================

def hash_file(path: str | Path) -> str:
    """Return the SHA-256 of a file's raw bytes. Computed once, at intake."""
    sha = hashlib.sha256()
    with open(path, "rb") as fh:
        # read in chunks so large PDFs do not load fully into memory
        for block in iter(lambda: fh.read(65536), b""):
            sha.update(block)
    return sha.hexdigest()


# =====================================================================
# SECTION 3 — TEXT EXTRACTION
# =====================================================================

def _extract_text(path: str | Path) -> str:
    """Pull the text layer out of a PDF, page by page, joined with newlines."""
    parts: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)


# =====================================================================
# SECTION 4 — CLAUSE SPLITTING
# SEBI circulars number provisions like "46.1", "46.2". We detect the
# start of each numbered clause and slice the text between starts.
# =====================================================================

# Matches the start of a numbered clause at the beginning of a line:
#   "46.1 For trades not covered..."  ->  group(1) = "46.1"
# Also matches a bare top-level paragraph number like "46." (the parent).
_CLAUSE_START = re.compile(
    r"^\s*(\d{1,3}(?:\.\d{1,3})*)\.?\s+",
    re.MULTILINE,
)

# Lines that are sub-headings (no number, title case, short) — captured so a
# clause can carry the heading it sits under.
_LIKELY_HEADING = re.compile(r"^[A-Z][A-Za-z ,’'/()-]{6,80}$")


def split_into_clauses(full_text: str) -> list[ClauseChunk]:
    """
    Walk the document text and cut it into numbered clauses.

    Strategy: find every clause-number start, then each clause runs from its
    own start to the next start. The nearest preceding heading line is attached
    so the clause knows its context (e.g. "Creation of pledge for unpaid
    securities").
    """
    # 1. locate every clause-number start position
    starts = [(m.start(), m.group(1)) for m in _CLAUSE_START.finditer(full_text)]
    if not starts:
        return []

    # 2. precompute heading lines with their positions, for context lookup
    headings: list[tuple[int, str]] = []
    pos = 0
    for line in full_text.split("\n"):
        stripped = line.strip()
        if _LIKELY_HEADING.match(stripped) and not _CLAUSE_START.match(line):
            headings.append((pos, stripped))
        pos += len(line) + 1  # +1 for the newline we split on

    def heading_before(offset: int) -> Optional[str]:
        """Return the last heading that appears before this clause start."""
        found = None
        for hpos, htext in headings:
            if hpos < offset:
                found = htext
            else:
                break
        return found

    # 3. slice each clause from its start to the next clause's start
    clauses: list[ClauseChunk] = []
    for i, (start_pos, ref) in enumerate(starts):
        end_pos = starts[i + 1][0] if i + 1 < len(starts) else len(full_text)
        text = full_text[start_pos:end_pos].strip()
        clauses.append(
            ClauseChunk(
                clause_reference=ref,
                heading=heading_before(start_pos),
                text=text,
                char_start=start_pos,
                char_end=end_pos,
            )
        )
    return clauses


# =====================================================================
# SECTION 5 — THE PUBLIC ENTRY POINT
# =====================================================================

def ingest_pdf(path: str | Path) -> IngestedDocument:
    """
    Read one SEBI PDF end to end: hash it, extract its text, split it into
    clauses. Returns an IngestedDocument. No AI, fully deterministic — the
    same PDF always produces the same result.
    """
    path = str(path)
    document_hash = hash_file(path)
    full_text = _extract_text(path)
    clauses = split_into_clauses(full_text)
    return IngestedDocument(
        source_path=path,
        document_hash=document_hash,
        full_text=full_text,
        clauses=clauses,
    )
