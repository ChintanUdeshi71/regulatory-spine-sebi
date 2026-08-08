# Regulatory Spine

**Regulatory Spine turns SEBI regulatory text into approved, machine-checkable compliance rules, and puts them on one shared record that a broker and a regulator read from two angles, the broker to run its obligations, the regulator to supervise them.**

Built for the SEBI Securities Market TechSprint 2026.
Intermediary category: **stock brokers.**

**Live demo:** https://regulatoryspine-tradepenetrate.netlify.app/

---

## The problem

SEBI issues hundreds of circulars, master circulars, and amendments a year. Each is unstructured text that carries specific obligations for market intermediaries. Two things then have to happen, and today both are manual and slow:

1. **Translation**, someone has to read the new text, work out exactly what it requires, and map it onto the firm's operations. Done by hand, firm by firm, it is slow and inconsistent, similar brokers end up interpreting the same rule differently.
2. **Ongoing compliance**, the firm must then track every obligation, hold evidence that each is met, keep an audit trail, and catch gaps before they become regulatory findings.

The root cause is a format mismatch: **regulation lives as human-readable text, but operational systems need structured, machine-actionable rules.** Bridging that gap, turning regulatory intent into programmable, auditable logic, is what Regulatory Spine does.

---

## What the product does

Regulatory Spine reads a SEBI document and produces, for every obligation inside it, a record that carries four things together: the **plain-language rule**, the **exact source clause and its rank in the legal hierarchy**, a **compiled rule a machine can run**, and a **confidence score with a human sign-off**. Those records live in a time-aware graph, so the same obligation can be asked about at any past date, traced to its source, and checked against a firm's records.

The same graph serves two users:

**The broker (looking forward, "what must I do?")**
- Sees only the obligations that apply to its licence and activities, not the entire rulebook.
- For each obligation: the source text, a one-sentence plain reading, the compiled rule, and, where the rule has been compiled, a live check against the firm's records that flags breaching entries down to the client and date.
- Sees what changed when a new circular lands, and what that change touches.

**The regulator (looking backward, "prove what happened")**
- Sees every firm on a licence at once, colour-coded by compliance, the uneven implementation across similar firms, made visible without an inspection.
- Drills into any firm to see its posture at three levels (entity, transaction, periodic) and how each breach was detected.
- Can ask what the rulebook was on any past date, see what the firm did about each obligation, and export the decisions with their audit trail.
- Because the regulator reads the same live results the firm writes, it can nudge a firm to cure a breach *before* it becomes a formal finding.

## The legal hierarchy it understands

SEBI's instruments are not flat, they sit in a hierarchy of legal force, and the system has to know the order, because a lower-ranked instrument can never override a higher one. The authority runs, highest first:

- **Act** (Parliament), the primary law, e.g. the SEBI Act 1992. Everything derives its power from here.
- **Rules** (Central Government), detailed law made under an Act.
- **Regulations** (SEBI), SEBI's own detailed law, e.g. the Stock Brokers Regulations 2026. In practice this is the operative instrument for almost every obligation.
- **Notification** (SEBI / Government), brings provisions into force, sets dates, grants exemptions.
- **Master Circular** (SEBI), a consolidation of many circulars into one operational document.
- **Circular** (SEBI), a single operational instruction to the market.
- **Guidelines / Advisory** (SEBI), guidance on how to comply.

Two facts shape the design. First, a **Master Circular is reissued, not amended in place**, a new edition supersedes the old one wholesale, while a later **circular can amend a single paragraph** inside a live Master Circular. The system handles both. Second, every obligation the system extracts carries its instrument's rank, so a broker or regulator always sees *under what authority* a rule exists and *which rule wins* when two conflict.

---

## The three levels: how an obligation is checked

Not every obligation is proven the same way. Each is one of three levels, and the level decides what "a breach" even means, which is why a compiled rule has to know its level.

- **Entity level**, a standing duty about the firm itself. *Example: maintain a written unpaid-securities policy.* Checked once: the firm either has the policy on file or it does not.
- **Transaction level**, fires once per event. *Example: when a client's shares go unpaid, auto-pledge them to a CUSPA account.* Checked per record: every relevant pay-out is tested, and each failing one is a breach with a client and a date.
- **Periodic level**, recurs on a calendar. *Example: a quarterly review of unpaid-securities handling.* Checked per cycle: was it done in the required window.

The regulator view groups a firm's obligations by these three levels, so supervision reads the way compliance actually works, structural duties, per-trade duties, and recurring duties, each checked in its own way.

---

---

## Reading, then compiling: two separate steps

The system does two different jobs to a clause. They are separate steps, and keeping them apart is what makes the design honest.

**Step 1, Reading (applies to all clauses).**
The AI reads each clause into a structured obligation, with a confidence gate: a high-confidence reading stands on its own; a low-confidence one is held for a human to confirm or correct. This step is only about *accuracy, did we read the clause correctly?* Every applicable clause is read and placed on the shared spine with its source text, its rank in the legal hierarchy, its plain-language meaning, and its status (in force, applies, superseded). This is the **coverage** step, and it is complete: the regulator sees the whole applicable rulebook per firm as reference.

**Step 2, Compiling to a live rule (applies to a growing subset).**
Compiling takes a read obligation and expresses it as a small machine rule, a domain-specific language (DSL) of the form WHEN / IF / REQUIRE / WITHIN, that can run against a firm's records and flag breaches. This is the **live-rule** step, and it only exists for clauses whose rule has been built. A clause with no compiled rule has nothing to check against records yet, so it shows its status but no breach data. This is not a gap being hidden, you cannot check records against a rule that has not been written.

These two steps are independent. The confidence gate in reading is about accuracy; it is not the same as deciding a clause is compiled. A clause can be read with high confidence (no human needed) and still await a compiled rule; the number of compiled rules reflects engineering done so far, not how many readings a human touched.

### What this means in the demo, and the roadmap

- **All applicable clauses** are read and on the spine as reference, reading is complete today.
- **Six clauses** are compiled to live DSL rules, on the Para 46 unpaid-securities scenario. Those six stream results to the shared spine at event time, where the **broker sees its own breaches and the regulator sees the same live view on their tab**, one record, two views, no filing or inspection.
- **The rest follow over time.** Clauses are compiled in priority order, the high-frequency, high-risk transaction duties first, where breaches are common and costly; a once-a-year filing waits. The same AI pipeline that reads a clause can also *propose* its DSL for a human to confirm, so compiling itself speeds up as the system matures.

The honest one-line summary: **coverage is complete now; live enforcement grows clause by clause as rules are compiled.**

### The concrete scenario it is demonstrated on

The **Para 46 amendment** (3 July 2026) on handling clients' unpaid securities (CUSPA). The system takes the amendment, extracts its six obligations, threads them into the existing Master Circular (the old Para 46 is superseded, not deleted), and runs them. For example, clause 46.10 , 

> *"if a pledge is neither invoked nor released within five trading days after pay-out, the depository shall auto-release it at the end of the sixth trading day"*

,  becomes a compiled rule (WHEN a payout is created, IF not released after five days, REQUIRE auto-release within six) that runs against pay-out records and surfaces every breaching entry, each traceable back to the exact clause and the hash of the source PDF.

---

## How it works, end to end

The system is four stages. Only one uses AI, and it never makes the final call.

1. **Ingest (no AI).** Read the PDF, take a SHA-256 hash of it at intake (the integrity anchor), and split it into numbered clauses. The same PDF always produces the same result.

2. **Extract (the only AI, with guards).** For each clause: a cheaper **maker** model drafts the obligation with a verbatim quote from the source. A **free deterministic check** confirms that quote actually appears in the clause, a hallucinated quote is vetoed for free, before any second model runs. A stronger **checker** model then re-scores the draft against the source. Anything below the 0.80 confidence threshold is not auto-approved, it is held for a human officer.

3. **Graph (no AI).** Approved obligations become nodes in a time-aware graph: each obligation has an identity that persists across versions, so an amendment adds a new version and supersedes the old one without erasing history. Every instrument sits on the authority axis (Act → Regulation → Master Circular → Circular), so the system knows which rule outranks which.

4. **Query and audit (no AI).** All compliance answers are deterministic graph queries, fast, cheap, and identical every time. Every state change is written to an append-only, hash-chained audit log: alter a past record and the chain breaks visibly.

---

## Why a regulator can trust it

- **Human in the loop.** No obligation goes live on one model's word, maker drafts, a free check vetoes invented quotes, a checker verifies, and low-confidence extractions wait for a human.
- **Traceability.** Every obligation traces in one query to its exact SEBI clause and the hash of the source PDF.
- **Time-travel.** Every fact carries a validity date and a record date, so the system can prove what the rule was, and what it knew, on any past date, two dates, two correct answers.
- **Tamper-evidence.** The audit chain is append-only and hash-linked; altering history breaks it visibly.
- **It never certifies compliance.** It surfaces evidence and flags apparent gaps; the judgment stays with the compliance officer and the regulator.

---

## Which artifact is which, no ambiguity

This submission has one product, presented two ways.

- **The main deliverable is the demo:** https://regulatoryspine-tradepenetrate.netlify.app/ That is the product: the full broker and regulator experience, the shared spine, the reading and live-rule steps, the audit trail. Open it in any browser, no install. Watch the demo video against this. The same file also ships in this repo under `demo/`.

- **This repository is the engine that proves the demo is real.** It is a working reference implementation of the same system, real PDF ingestion, real maker-checker AI extraction, a real graph database, real deterministic queries. Its UI (`app/main.py`) is a functional reference interface over that engine, deliberately plainer than the demo; its job is to let an inspector run the machinery and confirm nothing is faked, not to re-create the polished experience. Same system, one built for viewing, one for inspection.

## Run the engine (no API key needed)

```
pip install -r requirements.txt      # installs the app framework and dependencies
streamlit run app/main.py
```

On first launch it builds its graph from the pre-extracted obligations in `data/prebuilt/` and works fully offline, search, point-in-time replay, gap detection, decision export, and the tamper test. One command drives everything; there is no manual file sequence.

To prove the AI does the work (optional, needs a key):

```
cp config/.env.example .env      # then paste your OPENROUTER_API_KEY
python -m spine.run_pipeline --corpus data/corpus
```

Or upload a SEBI PDF in the app and paste a key at demo time, it ingests, detects what the document amends, threads it into the graph, and runs the real maker-checker extraction. With no key it still ingests and shows the clauses for review; it never crashes.

## How the code is organised

Each folder maps to a Part of `docs/SPEC.md`, the full conceptual model.

```
spine/
  schema.py     every node and edge in the graph
  ingest/       read a PDF, hash it, split into clauses, no AI
  extract/      maker drafts, a free check verifies the quote, a checker re-scores
  llm/          maker/checker model clients (OpenRouter, or local Ollama)
  graph/        build the graph and run Cypher (Kuzu now, Neo4j at scale)
  query/        as-of-date replay, gap detection, search, decision export
  audit/        the append-only, hash-chained audit trail (the tamper test)
  build_demo.py loads the prebuilt obligations + one sample broker

app/main.py     the reference UI over the engine
config/          models, thresholds, controlled vocabulary (YAML)
data/prebuilt/   extracted obligations, so it runs with no key
data/corpus/     put the three SEBI source PDFs here (see that folder's README)
docs/SPEC.md     the full conceptual model, read this to go deep
demo/            the hosted product demo, as a standalone file
```

See `docs/SPEC.md` for the complete model and `DEPLOY.md` for hosting.
