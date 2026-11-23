# Onboarding guide

A tutorial that takes a new team member from zero to a first merged change. The rule — `checklist.md#onboarding`; template — `results/onboarding.md`.

---

## <a id="path"></a>Path

- The goal is stated: "By the end you run the service locally and merge a small change".
- Ordered stages with a time estimate: access → tools → local run → tests → first task → deploy.
- Every stage ends with a check the newcomer can do alone: "`make test` prints `ok`", "you see the dashboard".
- Access requests — a list: system, who approves, how long it takes, a link to the request form. Why: waiting for access is the longest step; start it first.
- Tools with exact versions and the install command per platform; other platforms — "not covered" (`checklist.md#platforms`).
- A first task — small, real, with a known reviewer.

## <a id="map"></a>Map of the system

- One page: the main components, what each owns, links to their READMEs and diagrams (slot `docs.guides` (`doc-diagrams`)).
- Glossary of the team's terms and abbreviations.
- Where things are: repositories, dashboards, logs, the tracker, the docs, chat channels.
- Who to ask: by topic, a role or a channel, not only a person's name.

## <a id="keep"></a>Keep it working

- Each newcomer follows the guide as written and fixes what failed in the same week. Why: the newcomer is the only reader who sees the gaps.
- A setup step that fails on a clean machine — a defect of the guide, fixed like a bug.
- The owner team and the last check date are named at the top.
- Links to rules, not copies: the coding style, the review process, the release process stay in their own documents (`checklist.md#one-place`).
