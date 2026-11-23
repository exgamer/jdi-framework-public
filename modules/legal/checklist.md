# Checklist of the "contract review" direction

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING], **I** — [INFO]. "By program" — `verify.py`.

- <a id="all-points"></a>**E** All form points are reviewed (acceptance, warranty, liability cap, confidentiality, force majeure, IP, personal data, termination, governing law, language and the rest — by program); one absent from the document — "none" with a risk — `legal-point-missing`
- <a id="cite"></a>**E** Every conclusion references a clause of the document; a quote is verbatim, a cut one — with «…» and without dropping an exception; a risk names its clause or "none" (by program) — `legal-no-citation`
- <a id="disclaimer"></a>**E** The result starts with "Not a substitute for a lawyer" (by program): only the provided document, the laws' edition date, the jurisdiction; no "OK to sign" (by program) and no legal guarantees — `legal-advice-claimed`
- <a id="side"></a>**E** The party the contract is read for is named (by program); risks are for that party — `legal-no-side`
- <a id="type"></a>**E** The contract type (services, work, licence, supply, mixed) is named with the clauses behind it before norms are applied (by program: the line); a norm of another type — `legal-wrong-type`
- <a id="default-law"></a>**W** Each point is compared with what the law says without the clause (the default rule, its source) — that is the one-sidedness measure — `legal-mixed-interpretation`
- <a id="summary"></a>**E** Summary on top: the negotiating position and 3–5 key risks rated high, medium, low; risks — high to low, each rated (by program) — `legal-no-summary`
- <a id="proposals"></a>**E** Each high or medium risk has a proposal: current and proposed wording, priority (deal-breaker, important, nice), fallback (by program) — `legal-no-proposal`
- <a id="jurisdiction"></a>**W** The jurisdiction is named; its specifics (slot `legal.jurisdiction`) are checked; a law — from its official source or a mirror with "check against the official edition" — `legal-jurisdiction-gap`
- <a id="interpretation"></a>**W** Interpretation is separated from the document text — `legal-mixed-interpretation`
- <a id="money"></a>**W** Amounts, deadlines, penalties, liability caps — as numbers from the document — `legal-vague-terms`
- <a id="acceptance"></a>**W** Acceptance and payment procedure: what counts as delivery, objection period, payment term — `legal-vague-terms`
- <a id="liability"></a>**W** Liability: cap and carve-outs (intent, gross negligence, personal data, confidentiality, IP), indemnities, lost profit — `legal-vague-terms`
- <a id="pdn"></a>**W** Personal data transfer — legal basis, purpose, scope, retention named, or their absence noted — `legal-pdn-gap`
- <a id="questions"></a>**W** Questions for the lawyer are specific: the clause and what to clarify — `legal-weak-summary`
- <a id="order"></a>**W** Risks — in descending order of consequences — `legal-weak-summary`
- <a id="defined-terms"></a>**W** Defined terms are used as defined; a term used undefined or two names for one thing — noted with the clauses — `legal-vague-terms`
- <a id="conflicts"></a>**W** Clauses and annexes that contradict each other, and the order of precedence between them — named — `legal-vague-terms`
