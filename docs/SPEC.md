# Regulatory Spine — SEBI Legal Hierarchy and Amendment Taxonomy

This is the conceptual backbone of the system. Every schema field and every graph
edge derives from what is written here. It is kept separate from the code so a
lawyer can check it on its own terms.

Everything rests on separating two axes:

* **Authority axis** — where an obligation gets its legal force.
* **Time axis** — how an obligation changes across its life.

An amendment is an event on the time axis. It is never a rank on the authority
axis. Keeping these two apart is what keeps the model correct once many amendments
accumulate.

Two further ideas sit alongside the axes. **Applicability** decides who and what an
obligation binds. **Evidence, gaps and audit** turn the obligations into ongoing
compliance the system can actually manage and prove. Both are covered below.

\---

## Part 0 — SEBI's instrument structure

Before ranking anything, it helps to see the kinds of instrument SEBI works with,
because the system has to recognise each one and treat it correctly.

SEBI's authority flows down from the **SEBI Act, 1992**. Under that Act, SEBI and
the Central Government issue a family of instruments, and the market infrastructure
that SEBI oversees (exchanges, clearing corporations, depositories) issues its own
rules on top. The important structural fact is that SEBI **consolidates** its
operational guidance into **Master Circulars**.

A Master Circular is a single document that gathers many earlier circulars on one
subject into one place. SEBI does not amend it in place over time. Instead, SEBI
**reissues** it: a new edition supersedes the previous edition wholesale, and the
individual circulars it absorbs are formally rescinded. This is why the system must
handle **two granularities of change**:

* **Whole-document supersession** — a new Master Circular replaces an older one.
* **In-document amendment** — a later circular changes a single paragraph inside a
Master Circular that otherwise stays live.

Both occur in our corpus, and the prototype shows both. The current
Master Circular for Stock Brokers (17 June 2025) is itself the latest in a chain of
periodic reissues: 17 May 2023 → 22 May 2024 → 9 August 2024 → 17 June 2025.

\---

## Part 1 — The authority axis

This is the vertical hierarchy: which instrument outranks which. It answers two
questions the system must get right — *under what authority does an obligation
exist*, and *which obligation wins when two conflict*. SEBI's instruments fall into
three branches that must not be confused with one another.

Two words are used below and they mean different things. A **Branch** (A, B, C)
groups instruments by *kind*. A **Rank** (1 to 7) orders instruments by *legal
force*. The two are independent — Branch A alone spans several ranks, and Branch and
Rank numbers are not related to each other.

### Branch A — Normative instruments (the general rulebook)

These are the instruments that set rules for the **whole market**. They apply to
every entity of a given type, not to one named firm. This is the branch that
contains almost every obligation the system extracts. Ranked by legal force,
highest first:

|Rank|Instrument|Who makes it|What it is|
|-|-|-|-|
|1|**Act**|Parliament|The primary law. SEBI Act 1992; SCRA 1956; Depositories Act 1996. Everything else derives its power from here.|
|2|**Rules**|Central Government|Detailed law made by the *government* under an Act. e.g. SCR Rules 1957.|
|3|**Regulations**|**SEBI**|Detailed law made by *SEBI* under s.30 of the Act. e.g. Stock Brokers Regulations; LODR 2015; SECC 2018. Gazetted.|
|4|**Notification**|SEBI / Government|Gazetted notices that bring provisions into force, set dates, or grant exemptions.|
|5|**Master Circular**|SEBI|A consolidation of many circulars into one document. Operational.|
|6|**Circular**|SEBI|A single operational instruction to the market.|
|7|**Guidelines / Advisory**|SEBI|Guidance on how to comply.|

Two clarifications the table alone can hide. First, on **Rules vs Regulations**: in
day-to-day securities-market practice, SEBI **Regulations** (rank 3) are the operative
instrument for almost every obligation the system will handle. Central Government
**Rules** (rank 2) are rarer and subject-specific. The ranking above reflects legal
force *on conflict*, not everyday prominence — in a clash the government Rule prevails,
but in ordinary operation it is SEBI's Regulations that do the work.

Second, on **FAQs and Informal Guidance**: SEBI also issues FAQs, and Informal
Guidance under the 2003 scheme. These are deliberately kept **out of the rank ladder
above**, because they create no obligation. They only *interpret* existing
obligations, and Informal Guidance binds solely the applicant who asked for it. The
system stores them as interpretation attached to an obligation, never as a source of
obligation.

The key idea: **a lower instrument can never override a higher one.** A circular
cannot contradict a regulation; a regulation cannot contradict the Act. If it tries
to, it is *ultra vires* — beyond its power — and void. Rules (rank 2) and
Regulations (rank 3) sit close together because both are detailed law under the
Act; they are separated only because different authorities make them.

### Branch B — Adjudicatory instruments (orders against named firms)

These are **not** market-wide rules. They are enforcement actions aimed at **one
specific firm or person** — the output of SEBI acting as an enforcer or judge, not
a rule-maker. A direction suspending one broker's licence, or an order penalising
one adviser, lives here.

|Instrument|Power|What it is|
|-|-|-|
|**Directions**|s.11(4), s.11B SEBI Act|Enforcement directions against a named party — warning, suspension, debarment, disgorgement. Can be issued urgently and without prior hearing.|
|**Orders**|s.15A–15J, s.12(3)|Quasi-judicial decisions against a named party. Appealable to the Securities Appellate Tribunal.|

Why they must be kept separate from Branch A: a direction against Broker X changes
nothing for Broker Y. So in the system, Branch B attaches to a **specific entity**,
never to the general rulebook. It never overrides Branch A for the market at large.

### Branch C — Market-infrastructure rules (the exchange and depository rulebook)

A broker does not only answer to SEBI. It must also follow the rules of the
**exchange, clearing corporation and depository** it belongs to. These bodies are
approved and overseen by SEBI, so their rules are genuinely binding — for a broker,
an exchange bye-law is as operationally real as a SEBI circular.

|Instrument|Who issues it|Who it binds|
|-|-|-|
|**Exchange bye-laws, rules, circulars**|NSE, BSE, MSEI|Trading members|
|**Clearing corporation regulations**|NSCCL, ICCL, CCIL|Clearing members|
|**Depository bye-laws**|NSDL, CDSL|Depository participants|

This branch is not a footnote. Our own demo proves it: the Para 46 amendment
**delays its own start date until the stock exchanges issue operational
guidelines.** A SEBI obligation whose commencement depends on an exchange
instrument cannot be modelled unless Branch C exists. Where an MII rule and a SEBI
rule both apply, SEBI wins — but the MII rule is not optional.

### Inside a document (structure, not instruments)

Below the instrument level, a document has its own anatomy:
Chapter / Part → Paragraph / Clause / Regulation-number → Sub-paragraph / Proviso /
Explanation → **Obligation** (the actual "shall / shall not" duty the system
extracts).

### The precedence rule

When two obligations conflict, the system resolves it like this:

> Higher rank wins. Between equal ranks, the later effective date wins — \*\*unless\*\*
> a savings or transitional provision deliberately preserves the older rule for
> certain past acts, in which case the older rule governs those acts. Branch B
> binds only its named firm and never overrides the general rulebook.

This has judicial backing. *NSE v. Union of India* (Delhi HC) states the
statute-over-regulation-over-circular hierarchy; *Babaji Kondaji Garad* (SC, 1984)
confirms a statute prevails over any subordinate rule that conflicts with it.

### The authority chain is stated in the document itself

A useful practical fact: **SEBI instruments name their own parent authority.** The
Para 46 amendment says it is issued under s.11(1) of the SEBI Act, read with
Reg 50 of the Stock Brokers Regulations 2026, Reg 51 of SECC 2018, and Reg 97 of
the Depositories Regulations 2018. So the chain from circular up to Act is
**readable straight from the text** — the system extracts it rather than guessing.

\---

## Part 2 — The time axis

The authority axis is a snapshot. The time axis is how obligations move as SEBI
amends them. This is what lets the system answer "what was the rule on this date"
and prove it.

**One definition, used throughout this document.** Every fact in the system carries
two dates, and they are named consistently from here on:

* its **validity date** — when the fact was in force in the real world, and
* its **record date** — when the system learnt of it.

These two dates are the foundation of the time axis and of auditability (Parts 6, 7
and 8). Wherever this document discusses "what applied when" or "what the system knew
when," it is these two dates at work.

### Identity vs version

* **Obligation identity** — the stable thread that persists across every change.
"The unpaid-securities handling obligation" is one identity forever.
* **Obligation version** — the content at one point in time. The pre-amendment
Para 46 and the post-amendment 46.1–46.14 are two versions on the same identity.
Each version carries its own citation, effective dates, and approval.

Amendments **append**. Nothing is ever edited or deleted.

### Why append-only is a legal requirement, not a preference

The Master Circular's own rescission language proves the point. Alongside rescinding
older circulars it adds a **savings clause**: anything done under the old provision
is "deemed to have been done under the corresponding provision" of the new one, and
past rights and liabilities "remain unaffected."

So rescission is **not** retroactive erasure. Acts done under the old rule stay
valid and are still judged against the old rule. A system that overwrote the old
version would wrongly report a past-compliant broker as non-compliant. Keeping every
version is what makes the model legally faithful. In the graph this is a typed edge:
`DEEMED\_UNDER`, carrying the verbatim savings text.

### Supersession types (grounded in real SEBI drafting)

|Type|Meaning|Real SEBI phrasing|
|-|-|-|
|`supersede\_document`|Whole document replaces a whole prior document|"shall supersede the Master Circular … dated …"|
|`rescind` / `withdraw`|Instruments withdrawn on consolidation|"shall stand rescinded"|
|`repeal`|A regulation or Act is repealed|"… Regulations, 1992 shall stand repealed"|
|`amend`|A named provision is changed|"amend Paragraph 46 of the Master Circular"|
|`substitute`|Words or a clause swapped|"for the words X, substitute Y"|
|`replace`|A clause replaced in full|"clause X is replaced by the following"|
|`insert`|A new provision added|"after clause X, insert"|
|`omit`|A provision removed, no replacement|"shall be omitted"|
|`add\_proviso`|A condition or carve-out attached|"provided that this shall not apply to …"|
|`add\_explanation`|A clarification attached|"Explanation.—For the removal of doubts …"|
|`split`|One provision becomes several|Para 46 → 46.1–46.14|
|`merge`|Several combined into one|consolidation on reissue|
|`extend\_applicability`|Widens who or what is covered|"shall also apply to …"|
|`restrict\_applicability`|Narrows who or what is covered|"shall apply only to …"|
|`change\_effective\_date`|Moves when force begins|deferral circulars|
|`revive`|A withdrawn provision restored|rare, but must be representable|

### The TYPE × LEVEL grid

An amendment has both a **type** (what kind of change) and a **level** (what it
changed): `document`, `chapter`, `paragraph`, `sub\_paragraph`, or `obligation`.
"Substitute words in Para 46.3" is type `substitute`, level `sub\_paragraph`.
"Supersede the 2024 Master Circular" is type `supersede\_document`, level `document`.
Recording both is what makes the taxonomy a system, not a flat list.

### Effective dates are not always dates

A critical finding from the live amendment (3 July 2026, amending Para 46). Its
provisions come into force on **three different bases inside one circular**:

1. **Absolute** — a stated calendar date.
2. **Relative to issuance** — "six months from the circular date" (Paras 46.12–46.14).
3. **Conditional on a third-party event** — "three months after the exchanges issue
operational guidelines" (Paras 46.1–46.11).

So the schema cannot assume "effective date = one date." It needs a
`valid\_from\_state` (`resolved` / `relative\_unresolved` / `conditional\_pending`), the
triggering condition stored as text, and a `trigger\_status`. One amending circular
can produce several versions with different start dates. Any system that assumes a
single date is wrong on real SEBI text — and this is a genuine differentiator.

### Amendments are themselves instruments

The amending circular is a document on the authority axis, with its own number,
date and rank, and it produces version edges on the time axis. It has a foot in
both. This is why "Act → amendment → rule" is wrong: the amendment is not a rank
between them, it is a document acting sideways on an existing obligation.

\---

## Part 3 — Applicability (who an obligation binds)

Not an axis — a set of properties on each obligation that decide whether a given
firm must comply. The master circular's fee, net-worth and deposit chapters are all
segment-differentiated, so this is real, not theoretical.

* `participant\_category` — stock\_broker, clearing\_member, depository\_participant,
investment\_adviser, research\_analyst, mutual\_fund\_amc, and so on.
**(The prototype populates `stock\_broker`.)**
* `participant\_sub\_category` — e.g. qualified\_stock\_broker; trading vs clearing member.
* `applicable\_segment` — cash, equity\_derivatives, currency\_derivatives, commodity,
debt, electronic\_gold\_receipt, execution\_only\_platform.
* `client\_category` — retail, institutional, NRI, FPI, where relevant.
* `cross\_participant` — true if the obligation binds more than one participant type
(KYC/AML, insider trading, cybersecurity, grievance redressal all do).

The whole spine — authority axis, amendment taxonomy, evidence and audit — is
**identical for every SEBI intermediary**. Only the corpus and these applicability
fields change. That is what makes this infrastructure rather than a broker-only
tool: one graph, partitioned by `participant\_category`, able to serve brokers today
and depositories or advisers tomorrow with no structural change.

\---

## Part 4 — Obligation levels (how an obligation is proven)

Every obligation binds at a **level**, and the level decides how you prove it and
how you detect a gap. All three levels are present in the corpus.

|Level|Meaning|Proof is…|A gap is…|Example|
|-|-|-|-|-|
|**entity**|A standing state of the firm|A state held continuously|The state is absent|Appoint a compliance officer (Reg 17); maintain minimum net worth (Reg 47)|
|**transaction**|Fires once per event|One artefact per occurrence|An event happened with no artefact|Auto-pledge unpaid securities to CUSPA (Para 46); contract note per trade (Reg 37)|
|**periodic**|Recurs on a calendar|A filing per period|A period closed with no filing|Half-yearly suspicious-activity report (Reg 24); audited accounts within six months (Reg 15)|

**Conditional** is a modifier, not a level: an obligation only binds if its
`condition` holds (Para 46 applies only to trades *not* under margin trading
facility). `obligation\_level` is a first-class field, because it selects which
gap-detection mechanism the system runs.

The prototype demonstrates the **transaction** level end to end using Para 46, and
models entity and periodic as ready.

\---

## Part 5 — Evidence, gaps and remediation (ongoing compliance)

Parts 1 and 2 turn regulatory text into structured obligations. That is only half
the problem. The other half is the daily work of a compliance team: for every
obligation the firm carries, is it actually being met, where is the proof, and what
is falling through the cracks. This part models that.

The idea is a simple chain. An **obligation** is met by doing something inside a
business **process**, which produces **evidence**. If the evidence exists and is
valid, the obligation is satisfied. If it is missing, that is a **gap**, and a gap
has to be **remediated**. The system tracks this chain for every obligation the firm
holds.

We will follow one real obligation through the whole chain: Para 46, the rule that
when a client does not pay for securities in full, the broker must auto-pledge those
securities to a CUSPA account and notify the client.

### Step 1 — The process layer: which workflow does this rule touch?

An obligation does not float in the air; it is discharged inside a real workflow. So
between the obligation and its evidence we place the firm's actual **process** —
client onboarding, settlement, margin reporting, grievance handling, and so on.

Para 46 lives inside the **settlement** process. We record this as a link:
`Obligation Para 46 → TOUCHES → Settlement process`.

Why this link matters. When a new circular amends Para 46, the system can instantly
answer "which of my workflows must change?" — it follows the TOUCHES links and says
"your settlement process is affected." Without the process layer, the system knows a
rule changed but cannot tell the firm what to actually go and fix. This link is what
turns a legal change into an operational to-do.

### Step 2 — Evidence: the proof that the obligation was met

When the firm does what the obligation requires, it produces a piece of proof. The
system stores this as an **evidence** record. For Para 46, the proof of compliance is
a CUSPA pledge record: for a given unpaid-securities pay-out, a pledge was created
in the CUSPA account and the client was notified.

Each evidence record captures what the proof is, when it was produced, by whom, which
specific event or period it covers, and a hash of the underlying document so it
cannot be quietly altered later. The system then draws a link:
`Evidence (CUSPA pledge for Client X's unpaid pay-out on 5 Aug) → SATISFIES → Obligation Para 46, for that event`.

The crucial detail is that evidence is **scoped to a window**. A CUSPA pledge for one
client's pay-out satisfies Para 46 only for *that* pay-out, not for the next one. A
quarterly report satisfies its reporting obligation only for *that* quarter. So the
system is never fooled into thinking one piece of proof covers everything — each
obligation instance needs its own matching evidence.

### Step 3 — Gaps: catching what is missing

A **gap** is simply an obligation instance with no valid evidence attached. The
system looks for these continuously, and — importantly — it finds them with a plain
database query, **no AI involved**. That makes gap detection fast, cheap, and
completely explainable: the system can always show exactly why something was flagged.

How a gap is found depends on the obligation's level (from Part 4), because "missing
proof" means something different at each level:

* **Transaction level (Para 46).** The system watches the stream of unpaid-securities
pay-outs. For each pay-out it asks: is there a CUSPA pledge covering it within the
required window? If a pay-out happened on 5 August and no matching pledge exists,
that is a gap — a real event with no proof it was handled correctly.
* **Entity level.** The system checks whether a required standing state exists at all.
"Does the firm currently have an appointed compliance officer?" If not, that is a gap.
* **Periodic level.** The system watches the calendar. "The half-year closed on
30 September — was the suspicious-activity report filed?" If the period passed with
no filing, that is a gap.

Each gap the system raises records which obligation is unmet, for which firm, how
serious it is, and when it was caught.

### Step 4 — Remediation: closing the gap before it becomes a finding

Finding a gap is not the end; the point of the whole system is to fix it before the
regulator does. So a gap is a living record that moves through states:
**open** (just detected) → **remediating** (the firm is acting on it) → **closed**
(evidence now supplied and verified). A firm may also mark a gap **accepted\_risk**
with a documented reason, if it consciously decides not to act — which is itself a
recorded decision the regulator can later see.

For our example: the system flags that Client X's 5 August unpaid pay-out has no
CUSPA pledge (gap: open). The compliance officer investigates and creates the missing
pledge (gap: remediating). The pledge record is now attached as evidence and the gap
closes (gap: closed). Every one of those steps is timestamped and kept forever, which
is exactly what Part 6 builds on.

\---

## Part 6 — Auditability and the two audiences

A regulated-compliance system is only trusted if it can prove what it did. Part 6 is
about that proof. The core idea is that the **same graph serves two different users**,
and because of how it is built, it serves both without any extra machinery.

### Two audiences, one graph

* The **broker** uses the system looking **forward**: what must I do, by when, what
proof do I owe, where are my gaps, and what just changed because of a new circular?
This is day-to-day compliance management.
* The **regulator** uses the same system looking **backward**: what rule applied on
this date, did this firm comply at the time, and can you prove the record has not
been tampered with? This is inspection and audit.

Here is why one graph can do both. Everything in the system is **append-only** —
nothing is ever edited or deleted, only added. So the trail the broker builds simply
by operating (every obligation approved, every pledge recorded, every gap opened and
closed) **is exactly the trail the regulator later inspects**. There is no separate
"audit log" that someone has to maintain and reconcile against reality. The
operating record and the audit record are the same thing. That is the whole
elegance: good compliance and good auditability come from one structure, not two.

### The audit trail: a tamper-evident chain

Every action that changes the system's state is written down as an **audit event** —
a circular was ingested, an obligation was extracted, an officer approved it, a piece
of evidence was submitted, a gap was opened, a gap was closed. Each event records
**who** did it (a named officer, or a specific AI model version), **when**, and
**what** it acted on.

The events are linked into a chain: each new event carries a fingerprint (hash) of
the event before it. This is what makes the trail **tamper-evident**. If anyone goes
back and alters a past record — changes a date, deletes an approval — the fingerprints
no longer line up, and the break is immediately visible. In the live demo this is the
"tamper test": we deliberately alter one past record and the system flags the chain as
broken. A regulator does not have to trust that the record is intact; they can verify
it.

### Traceability: every answer traces back to source

When the system says "Broker X has a gap on Para 46," a regulator's natural next
question is "says who, and on what basis?" The system answers that in a single query
that walks the full chain backwards:

> the \*\*gap\*\* → the \*\*obligation version\*\* it breaches → the \*\*approval\*\* that put
> that obligation live (with the officer's signature) → the \*\*extraction\*\* that
> produced it (with the AI confidence score and model version) → the exact \*\*clause\*\*
> of the source circular → the \*\*hash\*\* of the original PDF.

Every claim the system makes can be walked back, in one hop each, to a specific line
in a specific document that provably has not changed. Traceability is not asserted in
a slide; it is a path in the graph that anyone can follow.

### Time-travel: proving what was true, and what was known, on any past date

This is the regulator's strongest guarantee, and it relies on the two dates defined
in Part 2 — the **validity date** and the **record date**.

They answer two different questions:

* **"What was the rule on 15 March?"** The system selects the obligation version whose
validity date window contains 15 March, and returns the rule as it actually stood
then — not today's version. So a compliance report from last year can be replayed
exactly as it was, and judged against the rule that applied at the time.
* **"When did the firm's system know about the change?"** Suppose a gap appears in a
report only after a certain circular was ingested. The record date proves the system
could not have flagged it earlier, because it did not yet know. This defends the firm
against unfair hindsight — it is judged on what was knowable at the time, not what is
known now.

Together, these let the system reconstruct the exact state of compliance — the rules,
the evidence, the gaps — as of any date in the past, and prove that reconstruction is
faithful. That is what makes the record trustworthy to a regulator rather than merely
informative.

\---

## Part 6A — The shared spine: governance as public digital infrastructure

Part 6 established that one append-only graph serves the broker looking forward and
the regulator looking backward. This part states the model that follows from it: the
spine is **shared infrastructure**, not a private tool each firm runs in isolation.

The idea is one rail, written to once and read by both sides. SEBI issues a rule into
the spine. Each firm adopts that rule, runs it against its own records, and writes the
signed result — pass or breach, with evidence or a flagged gap — back to the same
tamper-evident ledger. The regulator reads that ledger. Neither side holds a private
copy of the truth: there is one corpus and one chain, seen from two directions. This
is what makes the approach *governance as digital public infrastructure* rather than a
broker-only product — the same reasoning as Part 3's "one graph, partitioned by
participant," extended from *who it serves* to *who writes and reads it*.

### Reading and compiling: two separate steps

A precise distinction, because overclaiming here is easy. The system does two
different jobs to a clause, and they must not be conflated.

* **Reading — applies to every clause.** The AI reads each clause into a structured
obligation, with a confidence gate: a high-confidence reading stands on its own; a
low-confidence one is held for a human to confirm or correct (Part 6). This step is
only about *accuracy — was the clause read correctly?* Every applicable clause is
read and placed on the shared spine with its status: in force or not, applies to
this firm or not, adopted or not, current or superseded. The regulator sees the
whole applicable set as a reference map per firm. This is **coverage**, and it is
complete.
* **Compiling — applies to a growing subset.** Compiling takes a read obligation and
expresses it as a machine rule (the `compiled\_rule` DSL, Part 12) that runs against
a firm's records and flags breaches. Only compiled clauses have this live check, so
only they stream **per-record results at event time** — a breach surfaces the moment
the rule fails, with a window to cure it before it hardens into a finding. A clause
with no compiled rule has nothing to check against records yet; it shows its status,
not breach data. This is not a gap being hidden — a rule that has not been written
cannot be run.

These two steps are independent, and conflating them is the error to avoid. The
confidence gate belongs to *reading* and is about accuracy; it does **not** decide
which clauses are compiled. A clause can be read with high confidence, needing no
human, and still await a compiled rule. So the number of compiled rules reflects
engineering done so far — not how many readings a human touched, and not a governance
gate on going live.

So the claim is: **coverage is complete now; live enforcement grows clause by clause
as rules are compiled.** In the prototype, every applicable clause is read and on the
spine; six are compiled to live DSL rules on the Para 46 unpaid-securities scenario
and stream results, while the rest are carried as read, ranked status. Compiling is
prioritised by risk and frequency — high-frequency transaction duties first — and the
same pipeline that reads a clause can propose its DSL for a human to confirm, so
compiling itself speeds up as the system matures.

### The regulator-to-firm signal (the proactive loop)

Because the regulator reads the same live results the firm writes, supervision can
become **proactive** rather than retrospective. Where compiled rules show
breaches still inside their cure window, the regulator can issue a **nudge** through
the spine — specific ("these records on this clause are still curable, fix before the
deadline") or general ("this clause is breaching across several firms; the requirement
may need clarification"). The firm receives the nudge on its own view and can act
before the gap becomes a formal finding. This extends Part 5's remediation states with
a signal the regulator can send, not only a state the firm moves through. It does not
change the boundary of Part 7: the system surfaces and signals; it does not certify or
adjudicate.

\---

## Part 7 — Point-in-time compliance: what did this firm's evidence show on that day?

Everything before this part gives us the pieces. This part joins them into the single
question a regulator actually asks in an inspection:

> "On this date, was this broker — at the entity level, and for each transaction —
> complying with the law that was in force \*\*on that same date\*\*?"

This is a different question from the traceability in Part 6. Part 6 traces a *rule*
back to its source line. This traces an *entity's actual conduct* forward against the
rule that governed it at the time. The system answers both, and this part is the one
that matters most for audit.

### How the picture is built

Pick a firm and a date — say Broker X on 5 August 2026. The system does four things:

1. **Find the rules that were in force that day.** Using the time axis (Part 2), it
selects the version of every obligation whose validity date window contains
5 August. Not today's rules — the rules as they stood then. If Para 46 had already
been amended by that date, it uses the amended version; if not, the older one.
2. **Find the obligations that applied to this firm.** Using applicability (Part 3)
and level (Part 4), it narrows to the obligations that actually bound Broker X —
its participant category, its segments, its client types.
3. **Check each obligation against the evidence that existed then.** For each
obligation in force and applicable that day, it asks: was there valid evidence,
within the required window, as the record stood on that date?

   * *Entity level:* did the firm have the required standing state on 5 August (e.g.
an appointed compliance officer)?
   * *Transaction level:* for each unpaid-securities pay-out on 5 August, was there a
matching CUSPA pledge? (This is the Para 46 case.)
   * *Periodic level:* had the filing due by that point actually been filed?
4. **Return a status per obligation** — evidence present, or an apparent gap — each
one traceable both ways: back to the source clause (Part 6), and back to the
specific transaction or entity-state and its evidence.

The result is a point-in-time picture: *"On 5 August 2026, of the 929 obligations
applicable to Broker X, 6 are compiled into live rules; for those, the system
flags an apparent gap — Para 46 for Client X's unpaid pay-out, which had no CUSPA
pledge on that date. The remaining applicable obligations are tracked as read, ranked status
pending compilation."* Every line of that statement can be opened up and
proven.

**One important boundary.** The system **surfaces evidence of compliance and flags
apparent gaps for review**. It does not certify a firm as compliant or non-compliant.
That judgment stays with the firm's compliance officer and, ultimately, the regulator.
The system's job is to make the evidence and the gaps visible and provable, not to
pass the verdict.

### Why "as it stood on that date" is the whole point

A firm must be assessed against the rule that applied **at the time of the conduct**,
using the evidence that **existed at the time** — not against today's rules or today's
records. Because the graph never overwrites anything and stamps every fact with its
validity date and its record date (Part 2), it can rewind to any past day and
reconstruct that exact picture. A system that overwrites its records cannot do this —
it can only ever show *now*, and would wrongly assess past conduct by present rules.

\---

## Part 8 — The logs, and how they serve audit later

Parts 5 to 7 describe what the system knows. This part is about the **record it keeps
of everything it did** — the logs — and why they are what makes a *later* audit
possible, sometimes years after the fact.

Every action the system takes is written to an append-only log as it happens. Nothing
is added retrospectively and nothing is edited. There are a few distinct logs, and
each answers a different audit question later:

* **The decision log** — every extraction, verification and approval. It records
which AI model proposed an obligation, which model checked it, the confidence
score, and which officer approved it, with a timestamp. *Later use:* if an
obligation is ever challenged, or if a model is later found to be faulty, this log
shows exactly how that obligation entered the system and lets the firm re-review
only what that model touched.
* **The evidence log** — every piece of proof submitted, hashed on arrival. *Later
use:* it proves a given document existed in a given form on a given date and has
not been altered since. This is what lets a regulator trust that evidence shown in
an inspection is the same evidence that existed at the time.
* **The gap log** — every gap opened, its remediation steps, and its closure, each
timestamped. *Later use:* it shows not just that a gap existed, but that the firm
detected it, when, and what it did about it. A gap found and fixed by the firm
looks very different in an inspection from one the regulator finds first — and this
log is the proof of the difference.
* **The access / query log** — including regulator inspections themselves. *Later
use:* it records who looked at what and when, so the audit process is itself
auditable.

Two properties make these logs trustworthy rather than just informative:

1. **They are chained.** Each entry carries a fingerprint of the entry before it, so
the logs cannot be silently edited after the fact. If someone alters or removes a
past entry, the chain breaks and the tampering is visible. (This is the tamper
test in the demo.)
2. **They are time-stamped in two dimensions** — when the thing happened, and when
the system recorded it. This is what lets an auditor, arriving much later,
reconstruct not just *what* was true but *what the firm knew and did at each
moment*.

The practical payoff: when an inspection happens — which may be long after the events
— the compliance team does not have to reassemble a story from scattered emails and
spreadsheets. The complete, unaltered, timestamped trail already exists, and it can
be replayed to show exactly what the firm was required to do, what it did, what it
knew, and when. That is the difference between hoping you can prove compliance and
being able to prove it.

\---

## Part 9 — The decision record: proving what the entity actually did

Parts 5 to 8 prove the *rule* is correct and track evidence and gaps. This part
covers the thing a regulator cares about most in an inspection: not just "was there
evidence," but "**what decision did the firm take, when, who took it, and under what
approved authority.**" A piece of evidence is an artefact; a decision is an act with
a responsible person behind it. The system records both.

### Every compliance action is a logged decision

When a firm does something to meet an obligation, that action is captured as a
**decision record**, not just a document. A `Decision` node carries:

* `what` — what was decided or done (e.g. "auto-pledge created to CUSPA, client notified").
* `when` — the exact date and time.
* `who` — the responsible actor (a named officer, a dealer, or an automated system acting under a named person).
* `made\_under` — the approved policy or prior decision this action flows from.
* `evidence\_ref` — the hashed artefact that proves it happened.
* `obligation\_version\_ref` — the obligation, at its correct version, this decision answers.

### The chain that makes a decision defensible

The `made\_under` link is the important one. An individual action is only defensible
if it descends from an **approved standing decision**. A dealer creating a pledge is
not making an ad-hoc call; they are acting under the unpaid-securities policy the
Chief Compliance Officer approved. The system records that descent, so an inspector
can walk the chain:

> the transaction (pledge for client C-2291) → \*\*made under\*\* → the firm's
> unpaid-securities policy → \*\*approved by\*\* the CCO on a date → \*\*answers\*\* →
> the obligation (Para 46.1) → \*\*traces to\*\* → the SEBI source.

Both directions are provable: downward from the rule to the specific act, and upward
from the act to the approved authority behind it.

### Decisions are recorded at each obligation level

Because obligations bind at three levels (Part 4), decisions are captured at each:

* **Entity-level decision** — a standing setup: "CUSPA account opened and written
policy adopted, by the CCO, on 12 Jul 2026, under Board Risk Management Policy v3."
* **Transaction-level decision** — a specific act: "for client C-2291's unpaid
pay-out on 5 Aug, pledge created and client notified at 16:41, by the settlement
system under dealer D-07, made under the CCO-approved policy."
* **Periodic-level decision** — a recurring act: "Q2 review completed 30 Sep, by the
compliance officer, reviewed by the CCO, under the standing quarterly schedule."

This is what lets the regulator view show, per obligation, exactly how the firm
complied at every level — each decision with its what, when, who, and approved basis
— rather than a bare compliant/gap flag. Like everything else, decision records are
append-only and enter the audit chain (Part 6), so they are timestamped and
tamper-evident.

\---

## Part 10 — Finding things: how search works for both users

A compliance graph is only useful if a person can reach the obligation they care
about. The problem statement's concern for "smaller intermediaries with limited
compliance resources" makes this a first-class requirement, not an afterthought.

The design principle: **one search that accepts either plain language or a precise
reference, available to both users.** The system does not assume the broker is naive
and the regulator precise — a SEBI officer may type everyday words, and a broker's
analyst may type exact section numbers. Search adapts to how the person thinks, not
to which view they are in.

### Two ways to type, one box

* **Plain-language (meaning-based) search.** "What do I do when a client doesn't pay
for shares" finds the CUSPA obligation even though it shares no keywords with the
legal text. This matches a query to obligations by *meaning*, using the semantic
approach carried over from the RegLens retrieval layer.
* **Precise-reference search.** "Para 46.1", "Reg 50", "Section 24" jumps directly to
the cited provision. This is an exact match on the structured references the graph
already holds.

The box detects which kind of input it received — a citation pattern versus natural
language — and routes accordingly, so the user never has to choose a mode.

### Structured filters alongside

For narrowing precisely, filters operate on fields the graph already carries: in
force on a given date, obligation level, participant category, evidence present or
gap, approved-by. These are deterministic graph queries (no AI), so they are exact,
fast, and reproducible — suited to a regulator's inspection workflow.

### Honest scope: one corpus loaded, others ready

Search runs over the loaded corpus. In the prototype that is the three SEBI
stock-broker documents. A query reaching outside it — a Companies Act section, say —
returns a graceful "not in the loaded corpus" rather than a wrong or empty answer.
This is correct behaviour and it demonstrates the modularity point: the search
mechanism is corpus-agnostic; only the SEBI corpus is loaded for the demo.

\---

## Part 11 — Modularity and maturity: honest boundaries

Two honest notes, because a regulated-domain solution should state its limits rather
than overclaim.

**What is genuinely modular.** The authority axis, the amendment taxonomy, the
obligation levels, the evidence/gap/decision/audit model, and the search mechanism
are all **participant- and corpus-agnostic**. Extending to depositories, investment
advisers, or another SEBI corpus is a configuration change, not a redesign — new
nodes and edges, not new schema. The graph and query layers do not know or care that
the loaded corpus is stock-broker circulars.

**Where extension needs real work.** Extraction quality is corpus-sensitive even when
the model is not. Pointing the pipeline at a new regulator or a very different
document style needs prompt tuning and a fresh gold set to re-establish accuracy.
"Modular" is therefore true for the data model and graph, and "adaptable with
focused effort" for extraction. Saying so plainly is more credible than claiming
universal plug-and-play.

**Maturity.** The prototype is built to be **verifiably correct on its demonstrated
scope** — measured extraction accuracy against a gold set, deterministic queries that
return the same answer every time, an append-only tamper-evident audit trail, and a
human-in-the-loop gate on every obligation. It is not yet **production-hardened** in
the sense of load testing, security review, and fault tolerance at scale. The honest
positioning is a proven prototype with a clear path to production hardening, not a
finished production system.

\---

## Part 12 — Schema (preview, not code)

Each obligation **version** node carries:

**Identity and time**
`obligation\_identity\_id`, `version\_number`, `valid\_from`, `valid\_from\_state`,
`valid\_from\_condition`, `trigger\_status`, `valid\_to`, `status`, `recorded\_at`

**Authority**
`source\_instrument\_type`, `instrument\_rank`, `instrument\_branch`
(normative / adjudicatory / market\_infrastructure), `issuer\_type`,
`enabling\_provision`, `parent\_instrument\_ref`, `binding\_scope`

**Provenance**
`source\_document\_ref`, `source\_document\_hash`, `clause\_reference`,
`verbatim\_snippet`, `char\_offsets`

**Obligation content**
`obligated\_party`, `obligation\_level`, `action`, `condition`, `deadline`,
`evidence\_type`, `obligation\_type`, `compiled\_rule`

The `compiled\_rule` field is the obligation expressed as a small **domain-specific
language (DSL)** — a WHEN / IF / REQUIRE / WITHIN form derived directly from the
structured logic, not hand-written beside it. It is what the gap-detection engine
actually runs against records, and it is shown in the prototype next to the plain
reading so a viewer can see the same rule as human text and as machine-checkable
logic. Because it is generated from the logic rather than authored separately, it is
provably faithful to the obligation, which is the point of the "regulatory text to
executable rule" claim.

**Applicability**
`participant\_category`, `participant\_sub\_category`, `applicable\_segment`,
`client\_category`, `cross\_participant`

**Amendment linkage**
`supersedes`, `superseded\_by`, `supersession\_type`, `supersession\_level`,
`savings\_clause\_applies`, `savings\_clause\_text`

**Assurance** (carried over from the existing RegLens pipeline)
`confidence`, `model\_version`, `decision\_history`, `approval\_signature`,
`approved\_at`, `maker\_cost\_usd`, `checker\_cost\_usd`, `cost\_usd`

**Other nodes:** `Instrument`, `Chapter`, `Clause`, `Process`, `Evidence`, `Gap`,
`AuditEvent`, `Participant`, `Decision`, `Policy`.

The `Decision` node (Part 9) carries `what`, `when`, `who`, `made\_under`,
`evidence\_ref`, `obligation\_version\_ref`, and `level`. The `Policy` node is an
approved standing decision (e.g. a CCO-approved policy) that individual decisions
descend from.

**Key edges:** `CREATES\_OBLIGATION`, `ENABLED\_BY`, `APPLIES\_TO`, `TOUCHES`,
`REQUIRES\_EVIDENCE`, `SATISFIES`, `HAS\_GAP`, `AMENDED\_BY`, `SUPERSEDES`,
`DEEMED\_UNDER`, `DECIDES` (Participant→Decision), `MADE\_UNDER` (Decision→Policy),
`ANSWERS` (Decision→ObligationVersion), `APPROVED\_BY` (Policy→actor), `AUDIT`
(chained).

\---

## Part 13 — Prototype scope and the integrity test

**Model in full:** all three branches, the whole supersession taxonomy, the
TYPE × LEVEL grid, the three effective-date states, the three obligation levels, the
applicability fields, and the evidence/gap/audit model. Modelling breadth is cheap
and is what gives the system integrity.

**Demonstrate end to end on real text:** the Para 46 amendment (3 July 2026,
unpaid securities → CUSPA). One case exercises `amend` + `split` (46 → 46.1–46.14),
two effective-date bases including a conditional Branch-C trigger, a savings
pattern, a transaction-level gap (an unpaid-securities pay-out with no CUSPA pledge),
the five-hop provenance trace, the as-of-date replay, and the tamper test.

**State as roadmap:** automatic detection of the remaining supersession types,
resolution of the conditional trigger when exchanges publish guidelines, the
Branch C corpus, and further participant categories.

### The integrity test

An unanticipated amending circular arrives. It enters as a new document node on the
authority axis and new version nodes on the time axis, joined by typed supersession
edges, with effective dates that may be absolute, relative or conditional, scoped by
participant and segment, obligations at their level, evidence and gaps flowing from
the level, every write an audit event. This is absorbed with **no structural redesign
of the model** — new instruments and amendments enter as new nodes and edges, not as
changes to the schema.

If that holds, the spine has integrity.

\---

## Corpus for the build

|#|Document|Reference|Role|
|-|-|-|-|
|1|Master Circular for Stock Brokers|SEBI/HO/MIRSD/MIRSD-PoD/P/CIR/2025/90, 17 Jun 2025|Primary corpus. Current edition.|
|2|Amendment to Para 46 (unpaid securities / CUSPA)|HO/38/11/(9)2026-MIRSD-POD/I/15382/2026, 3 Jul 2026|The live amendment. Drives the time-axis and gap demo.|
|3|SEBI (Stock Brokers) Regulations, 2026|SEBI/LAD-NRO/GN/2026/291, 7 Jan 2026|Rank-3 regulation. Repeal + savings of the 1992 Regulations.|

All references verified against the uploaded primary documents.

