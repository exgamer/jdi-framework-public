# Organization module template

Stub of a `kind: "org"` module (`core/modules.md`, «Organization module»): your company's conventions shared by its projects on any stack. `modules/_*` directories are templates, not modules: checks and `slots.py` do not load them.

How to make a module for your organization:

1. `python3 tools/modules/new.py org org-<company> --path <folder>` (connect — `--project <root>`), or copy the folder into the organization's repository and rename it `org-<company>`; the same name — in the manifest's `name`, your description — in `description`.
2. Fill the slots, each optional: no slot — the core rule (the "no slot" column of the contract's «Slots» table); delete an unneeded file with its line in `slots`. Stubs:
   - `git.md` — branches, branch flow, commit format, tracker key;
   - `code-review.md` — accepting an MR for review, approvals, comment prefixes and their levels;
   - `technical-approval.md` — what to approve before code and what to show;
   - `service.md` — what is mandatory in an organization service;
   - `api.md` — URL scheme, response format, pagination and errors;
   - `language.md` — language of comments, client errors, documentation;
   - `infra.md` — the company infrastructure summary for the whole team (sections fixed, `approaches/process/systems.md#infra`);
   - `tracker.md` — the tracker process: boards, issue types, links, required fields, components, title prefixes, the label of model-created issues.
   Own review tags — file `review-tags.md` and slot `review.tags` (layer after the stack tags). The org module does not fill stack `replace` slots (reference example, analyzers, SDK); it mentions stack rules by slot, not by path.
3. In `ab` keep the files that affect code writing (`code`) and review findings (`review`).
4. Put the module into the framework's `modules/` (copy or symlink) and check: `python3 tools/modules/check.py`; what is left to fill — `python3 tools/modules/ready.py <folder>`.
5. Connect to a project by a line in `.jdi/modules.json` — detection cannot recognize an organization:

```json
{"name": "org-<company>", "source": "{DF}/modules/org-<company>"}
```

or `python3 {DF}/tools/modules/slots.py --project <project root> --write --org org-<company>`.
