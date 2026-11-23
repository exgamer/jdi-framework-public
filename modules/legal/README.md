# Direction module "contract review"

Review of a contract or document → `docs/tasks/<key>/legal-review.md`: contract type, summary with rated key risks, all points (parties … liability cap, confidentiality, force majeure, IP, personal data, governing law, language) against the default law, risks high to low, redline proposals with priority and fallback, questions for a lawyer. **Not a substitute for a lawyer**: risks and questions, not a legal opinion. `verify.py` checks the form; meaning — the critic.

- Connecting: `{"name": "legal", "source": "{DF}/modules/legal"}` in the `modules` list of the project's `.jdi/modules.json`, then `install.sh <project>` — installs `jdi-legal-reviewer`.
- Chain (slot `chain`): `analyst` → `jdi-legal-reviewer:program` → `critic:critic`.
- Example: `/jdi review the service agreement docs/contracts/acme.pdf from the contractor's side`.
- Result form — `results/legal-review.md`, jurisdiction specifics — `jurisdictions/kz.md` (slot `legal.jurisdiction`; another country — the project fills the slot), reviewer checklist — `checklist.md`, tags — `review-tags.md`.
- Program check — `verify.py` (training example — `examples/legal-review.md`).
