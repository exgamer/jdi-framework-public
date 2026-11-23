# Direction module "marketing copy"

Brief and texts per channel in `docs/tasks/<key>/copy.md`. `verify.py` checks: the brief (key message, benefit, reason to believe, CTA, ad marking, CTA link with UTM), text length within the channel limit (Telegram — UTF-16), labels and the CTA link in every text, every number — in digits or words — in the facts table. Facts are checked by `factcheck`, meaning and tone by `critic`.

- Connecting: `{"name": "marketing", "source": "{DF}/modules/marketing"}` in the `modules` list of the project's `.jdi/modules.json`, then `install.sh <project>` — installs `jdi-copywriter`.
- Chain (slot `chain`): `analyst` → `jdi-copywriter:program` → `factcheck:critic` → `critic:critic`.
- Example: `/jdi a Telegram post and landing page text about a 20 % discount on the annual plan until November 30`.
- Result form — `results/copy.md`, reviewer checklist — `checklist.md`, tags — `review-tags.md`.
- Program check — `verify.py` (training example — `examples/copy.md`).
