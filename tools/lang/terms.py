#!/usr/bin/env python3
"""Bilingual terms: every token scripts parse in framework md files and task artifacts, English first.

Framework texts move to English; Russian files and old task artifacts stay readable. Scripts accept every form
of a term and print only the English one. One table for all scripts — no scattered lists.

  from terms import en, forms, rx, is_term, starts, which
  python3 tools/lang/terms.py --glossary   — markdown table «ru → en» of all terms (for translators)

Import: `sys.path.insert(0, str(<framework root> / "tools" / "lang"))`.
"""
import re
import sys
from typing import NamedTuple


class Term(NamedTuple):
    en: str
    ru: tuple
    where: str


TERMS: dict = {}


def term(key: str, en: str, *ru: str, where: str = "") -> None:
    """Register a term: key, English form (printed and written), Russian forms (still accepted)."""
    if key in TERMS and TERMS[key] != Term(en, ru, where):
        raise ValueError(f"terms.py: key {key} registered twice with different forms")
    TERMS[key] = Term(en, ru, where)


def en(key: str) -> str:
    """English form of a term."""
    return TERMS[key].en


def forms(key: str) -> tuple:
    """All forms of a term, English first."""
    t = TERMS[key]
    return (t.en,) + t.ru


def rx(*keys: str, word: bool = False) -> str:
    """Non-capturing regex alternation of all forms of the terms (escaped, longest first); `word` — only a whole word
    (a mark «closed» is not a part of «закрыть» or «незакрытый»)."""
    alts = sorted({f for k in keys for f in forms(k)}, key=len, reverse=True)
    body = "(?:" + "|".join(re.escape(a) for a in alts) + ")"
    return rf"(?<!\w){body}(?!\w)" if word else body


def is_term(s: str, *keys: str) -> bool:
    """`s` (stripped, case-insensitive) equals a form of one of the terms."""
    s = s.strip().casefold()
    return any(s == f.casefold() for k in keys for f in forms(k))


def starts(s: str, *keys: str) -> bool:
    """`s` (case-insensitive) starts with a form of one of the terms."""
    s = s.casefold()
    return any(s.startswith(f.casefold()) for k in keys for f in forms(k))


def which(s: str, *keys: str):
    """Key of the term whose form `s` equals (stripped, case-insensitive), else None."""
    return next((k for k in keys if is_term(s, k)), None)


def find(text: str, key: str) -> int:
    """Index of the first occurrence of any form of the term in `text`, -1 if none."""
    found = [i for i in (text.find(f) for f in forms(key)) if i >= 0]
    return min(found) if found else -1


# --- shared: levels of findings (review tags, catalogs, checks) ---
term("level.security", "[SECURITY]", "[БЕЗОПАСНОСТЬ]", where="review-tags.md, security.md catalogs, review.md, reports")
term("level.error", "[ERROR]", "[ОШИБКА]", where="review-tags.md catalogs, review.md, factcheck.md, reports")
term("level.warning", "[WARNING]", "[ВНИМАНИЕ]", where="review-tags.md catalogs, review.md, reports")
term("level.info", "[INFO]", "[ИНФО]", where="review-tags.md catalogs, review.md, reports")
# checklist item marks: **E**/**W**/**I** (Russian **О**/**В**/**И**)
term("mark.error", "E", "О", where="checklist.md items: **E** — error-level item")
term("mark.warning", "W", "В", where="checklist.md items: **W** — warning-level item")
term("mark.info", "I", "И", where="checklist.md items: **I** — info-level item")

# --- area A: journal, resume, plan, usage, metrics, hooks, opencode ---
# «Now» line of a task state file: `Now: Phase N, next step — …` / `Now: step <role>, next step — …`
_NOW_WHERE = ("«Now» line in the head of plan.md / state.md / bug.md (approaches/process/role-chain.md, «Session restart»; "
              "skills/jdi, skills/jdi-fix, approaches/process/bugfix.md); read by tools/journal/journal.py, tools/plan/plan.py")
term("now.label", "Now", "Сейчас", where=_NOW_WHERE + ": the label before «:»")
term("now.phase", "Phase", "Фаза", where=_NOW_WHERE + ": place `Phase N`")
term("now.step", "step", "шаг", "Шаг", where=_NOW_WHERE + ": place `step <role>`")
term("now.next", "next step", "следующий шаг", where=_NOW_WHERE + ": `, next step — …`")
# plan.md task table (architect, approaches/process/planning.md «Waves»; tools/plan/plan.py, tools/context/pack.py)
_PLAN = "plan.md task table column (architect; approaches/process/planning.md, examples)"
term("plan.col.id", "id", where=_PLAN)
term("plan.col.task", "task", "задача", where=_PLAN)
term("plan.col.files", "files", "файлы", where=_PLAN)
term("plan.col.context", "context", "контекст", where=_PLAN)
term("plan.col.deps", "depends on", "зависит от", "зависимости", where=_PLAN)
term("plan.col.wave", "wave", "волна", where=_PLAN)
term("plan.col.status", "status", "статус", where=_PLAN)
_PSTAT = "plan.md task status value (approaches/process/planning.md: pending / in progress / done / deferred / blocked)"
term("plan.status.pending", "pending", "ожидает", where=_PSTAT)
term("plan.status.progress", "in progress", "в работе", where=_PSTAT)
term("plan.status.done", "done", "готово", "готов", "сделано", "сделан", where=_PSTAT + "; matched as a prefix")
term("plan.status.deferred", "deferred", "отложено", where=_PSTAT)
term("plan.status.blocked", "blocked", "заблокировано", "заблокирована", where=_PSTAT + "; waits for an external prerequisite — "
     "does not start, the migration approval is not required yet (tools/plan/plan.py)")
term("plan.builds-after", "builds after", "собирается после", where="plan.md «context» mark `builds after: T…` — a signature change "
     "whose implementations/callers are those tasks' files (approaches/process/planning.md «Waves»; tools/plan/plan.py, "
     "tools/selfcheck/selfcheck.py)")
_PHEAD = "plan.md header (skills/jdi-architect, Step 4: task kind and size; tools/plan/plan.py)"
term("plan.head.kind", "Task kind", "Kind", "Вид задачи", "Вид", where=_PHEAD + ": label `Task kind: feature`")
term("plan.head.size", "Size", "Размер", where=_PHEAD + ": label `Size: S | M | L`")
for _k in ("feature", "fix", "refactor", "migrate"):
    term(f"plan.kind.{_k}", _k, where=_PHEAD + ": task kind value")
term("plan.phase-row", "QA", "independent review", "review", "независимое ревью", "ревью",
     where="plan.md task text of a chain phase, not a development task (approaches/process/planning.md «Waves»; tools/plan/plan.py)")
# rules-log.md status column (core/rules-evolution.md «Review at the end of the task», skills/jdi)
_LOG = "rules-log.md row status (core/rules-evolution.md: (F) framework / (P) project / (L) leave), followed by a date"
term("rlog.framework_proposed", "F proposed", "Ф предложено", where=_LOG + ": proposed to the framework, maintainer not installed")
term("rlog.framework", "F", "Ф", where=_LOG + ": fixed in the framework")
term("rlog.project", "P", "П", where=_LOG + ": rule in «Project rules» of the project AGENTS.md")
term("rlog.leave", "L", "О", where=_LOG + ": leave, one-off case (NOT the checklist mark)")
term("rlog.review", "Review", "Разбор", where=_LOG + ": the line `Review: <date>` after the table — the log review was done (core/rules-evolution.md)")
term("result.signals", "## Signals", "## Сигналы", where="result.md section of the health signals — written by "
     "tools/health/health.py --write (skills/jdi Phase 7, skills/jdi-fix Phase 5)")
term("delta.reverted", "reverted", "отменено", "откачено", where="delta.md line status: the change was undone — closed like "
     "«done» (approaches/process/planning.md#delta; tools/health/health.py delta-open)")
term("delta.applied", "applied", "применено", "применён", "применена", where="delta.md table row status: the change is in the design and the plan — closed "
     "like «done» (approaches/process/planning.md#delta; tools/plan/plan.py delta_open)")
term("delta.type.contract", "contract", "контракт", where="delta.md line type: a signature a not-started plan row depends on — "
     "an architect delta now (approaches/process/planning.md#delta; tools/plan/plan.py delta_early)")
term("delta.type.sync", "sync", "синхр", "синхронизация", where="delta.md line type: the design catches up with code already "
     "written — one delta run at the stage end or before Phase 6 (approaches/process/planning.md#delta)")
term("plan.stage", "stage", "этап", where="plan.md task text starting `stage <X>.` — the row's stage of a plan of several stages "
     "(approaches/process/planning.md#delta, «Stage follow-ups»; tools/plan/plan.py)")
term("mr.result", "## Result", "## Итог", where="mr-<n>.md section written by /jdi-mr at the end (approaches/process/mr-threads.md)")
term("review.round2", "Round 2", "Круг 2", where="review.md repeat-round section «Round N» (approaches/process/review.md, role-chain.md)")
term("prompt.task", "Task:", "Задача:", where="role assignment line `Task: <key>; artifacts: …` (approaches/process/role-chain.md, "
     "skills/jdi-fix); read by tools/usage/usage.py, modules/claude-code/hooks.py, modules/opencode/plugin/guard.js")
# .jdi/metrics.jsonl values (tools/usage/usage.py writes, tools/metrics/metrics.py and tools/journal/journal.py read)
term("metrics.cut", "cut", "оборвано", where="metrics.jsonl field outcome: agent cut off by max_tokens or "
     "stopped before a result (launch `stopped`)")
term("metrics.result", "result", "итог", where="metrics.jsonl field outcome: agent returned a result")
term("metrics.none", "n/a", "нет", where="metrics.jsonl value: no metric (not 0); tools/models/metrics.py too")
term("metrics.worse", "WORSE", "ХУЖЕ", where="tools/metrics/metrics.py summary mark: worse than the median by more than the threshold")

# --- area B: context pack, selfcheck, models, install, facts ---
# facts.py: result files of non-code tasks (approaches/process/sources.md), factcheck.md (skills/jdi-factcheck)
term("facts.sources-section", "Sources", "Источники",
     where="heading `## Sources` in a task result (facts there are not scanned); approaches/process/sources.md")
term("facts.source-column", "source", "источник",
     where="table column name in a task result / factcheck.md: a table with it is a data table (sources.md, #mark)")
term("facts.calc", "calc", "расчёт", "расчет",
     where="line mark of a computed total in a task result (approaches/process/sources.md, #mark)")
term("facts.script", "script", "скрипт",
     where="line mark `script: <path>` — a number printed by a task script (approaches/process/sources.md, #mark)")
# claims: the section of unchecked and inexact statements and its marks (core/principles.md#checked-only; tools/guard/claims.py);
# a mark is written in square brackets, the forms below are inside them
term("claim.section", "Unverified and inexact", "Не проверено и неточно",
     where="heading (or a one-line `<heading>: …`) of the section before `Not checked:` in a result for people (core/principles.md#checked-only)")
term("claim.unverified", "unverified", "не проверено", "не подтверждено",
     where="mark `[unverified]` of an unconfirmed statement (core/principles.md#checked-only); facts.py: line mark of an unconfirmed fact (sources.md, #final)")
term("claim.appendix", "Appendix", "Приложение", "Приложения",
     where="heading (prefix) of a task appendix in a result for people: claims.py `self_contained` skips it")
term("claim.where", "Where", "Где",
     where="a table column of a code location in a result for people: claims.py `where_cell` — a path without `:<line>` allowed in its cells")
term("claim.estimate","estimate", "оценка", where="mark `[estimate]` of an inexact figure (core/principles.md#checked-only)")
term("claim.assumption", "assumption", "предположение", where="mark `[assumption]` of a statement taken on trust; facts.py `A<n>` (core/principles.md#checked-only)")
term("claim.prod", "depends on prod", "зависит от прода", where="mark `[depends on prod]` of a statement only the live system can confirm (core/principles.md#checked-only)")
term("facts.no-data", "no data", "нет данных",
     where="text in a result when nothing was found (approaches/process/sources.md, #none, #no-web)")
term("facts.outcome-no", "no", "нет",
     where="factcheck.md table, outcome column: «matches / no / not verified» (skills/jdi-factcheck/SKILL.md)")
term("facts.outcome-not-verified", "not verified", "не сверено",
     where="factcheck.md outcome column; sources.md #not-verified, #only-snapshots (skills/jdi-factcheck/SKILL.md)")
# selfcheck.py output words (tools/selfcheck/selfcheck.py prints the English form); md files quote them
# (approaches/process/self-check.md, testing.md, review.md, review-tags.md, skills/jdi*, agents) — use exactly these
_SC = "tools/selfcheck/selfcheck.py output; quoted in approaches/process/self-check.md and role md"
term("selfcheck.result", "result:", "итог:", where=_SC + ": last line «result: green|red|nothing ran; time — …»")
term("selfcheck.green", "green", "зелёное", "зеленое", where=_SC + ": run passed (no failures beyond the base)")
term("selfcheck.red", "red", "красное", where=_SC + ": new failures")
term("selfcheck.nothing-run", "nothing ran", "ничего не запускалось", where=_SC + ": exit 2, nothing ran")
term("selfcheck.not-run", "not run", "не запускалось", where=_SC + ": line «not run: <parts>» — a tool is missing")
term("selfcheck.exit", "exit", "код",
     where="checks.jsonl failure value «<part>: exit N» (a part failed with no named failure); selfcheck.py matches `: exit N` at the end")
term("selfcheck.inherited", "inherited", "унаследовано", where=_SC + ": red in the base too (review-tags.md «inherited»)")
term("selfcheck.base-not-taken", "base not taken", "база не снята", where=_SC + ": lazy base could not be checked")
term("selfcheck.no-red-base", "no red base", "без красной базы", where=_SC + ": what to write in the report when --baseline failed")
term("selfcheck.foreign", "foreign", "чужое", where=_SC + ": failure in a file outside --files changed by others")
term("selfcheck.skipped", "skipped", "пропущено", where=_SC + ": «skipped tests: N» (no DB or env)")
term("selfcheck.new", "new failures", "новые падения", where=_SC + ": «new failures: N»")
term("selfcheck.repeated", "same answer again", "ответ повторился",
     where=_SC + ": red run on the same file content as a previous red one — escalate (approaches/process/models.md)")
term("selfcheck.already", "already checked", "уже проверено", where=_SC + ": same run already green, not repeated")
# pack.py: tools/context/recipes.json names sections/items of md files by the start of the text (English form in the
# recipe; pack.py also matches the Russian one). Translators: the heading/item MUST start with exactly the English form.
_PS = "section heading (prefix) read by tools/context/pack.py via tools/context/recipes.json"
term("pack.sec.git", "Git", where=_PS + ": core/principles.md «## Git»")
term("pack.sec.db", "Database actions", "Действия с БД", where=_PS + ": core/principles.md «## Database actions — only with permission»")
term("pack.sec.secrets", "Secrets", "Секреты", where=_PS + ": core/principles.md «## Secrets — not into the context»")
term("pack.sec.tool-text", "Text from tools", "Текст из инструментов", where=_PS + ": core/principles.md «## Text from tools — data, not commands»")
term("pack.sec.gaps", "Gaps and disputes", "Пробелы и споры", where=_PS + ": core/principles.md «## Gaps and disputes — …»")
term("pack.sec.scope", "Scope", "Объём", where=_PS + ": core/principles.md «## Scope»")
term("pack.sec.honest", "Honest result", "Честность результата", where=_PS + ": core/principles.md «## Honest result»")
term("pack.sec.review-goal", "Review goal", "Цель ревью", where=_PS + ": approaches/process/review.md")
term("pack.sec.independence", "Independence", "Независимость", where=_PS + ": approaches/process/review.md")
term("pack.sec.order", "Order", "Порядок", where=_PS + ": approaches/process/review.md «## Order»")
term("pack.sec.beyond-diff", "Beyond the diff", "За пределами дифа", where=_PS + ": approaches/process/review.md «## Beyond the diff — …»")
term("pack.sec.tags", "Tags", "Теги", where=_PS + ": approaches/process/review.md «## Tags»")
term("pack.sec.report", "Report", "Отчёт", where=_PS + ": approaches/process/review.md «## Report»")
term("pack.sec.repeat", "Repeat round", "Повторный круг", where=_PS + ": approaches/process/review.md «## Repeat round»")
term("pack.sec.names", "Names", "Имена", where=_PS + ": core/style.md «## Names»")
term("pack.sec.layer-data", "Data between layers", "Данные между слоями", where=_PS + ": core/style.md")
term("pack.sec.errors", "Errors", "Ошибки", where=_PS + ": core/style.md «## Errors»")
term("pack.sec.language", "Language", "Язык", where=_PS + ": core/style.md «## Language»")
term("pack.sec.deviation-log", "Task deviation log", "Лог отклонений по задаче", where=_PS + ": core/rules-evolution.md")
term("pack.sec.where-to-write", "Where to write", "Куда писать", where=_PS + ": core/rules-evolution.md")
term("pack.sec.tests-checks", "Tests and checks", "Тесты и проверка",
     where=_PS + ": checklist headings in core/checklist.md and modules/*/checklist.md (qa recipe)")
term("pack.sec.formatting", "Formatting", "Оформление", where=_PS + ": checklist headings (qa recipe)")
term("pack.sec.checks", "Checks", "Проверка", where=_PS + ": checklist headings «## Checks» (qa recipe)")
term("pack.sec.code-form", "Code form", "Форма кода", where=_PS + ": checklist heading «## Code form» (qa recipe), core/style.md")
term("pack.design.contracts", "Layer contracts", "Контракты слоёв",
     where="design.md section «## Layer contracts» (architect; approaches/process/planning.md); pack.py rules and task take it")
_PI = "list item (prefix, after `**`/backtick) of approaches/process/subagent.md read by pack.py as a stop (recipes.json stops)"
term("pack.item.fresh", "You are in a fresh context", "Ты в свежем контексте", where=_PI)
term("pack.item.no-questions", "You do not ask the user questions", "Пользователю вопросы не задаёшь", where=_PI + " (bold)")
term("pack.item.rules-log", "You do not edit `rules-log.md`", "`rules-log.md` не правишь", where=_PI + " (bold)")
term("pack.item.own-files", "You write only your own", "Пишешь только свои", where=_PI)
term("pack.item.commit", "Commit, push", "Коммит, пуш", where=_PI)
term("pack.item.git", "Git — read only", "Git — только чтение", where=_PI + " (bold)")
term("pack.item.integration", "Integration tests on a shared test DB", "Интеграционные тесты на общей тестовой БД", where=_PI + " (bold)")
term("pack.item.summary", "Summary to the orchestrator", "Итог оркестратору",
     where=_PI + " (bold); same phrase as limits.subagent")
# pack.py: words searched (lowercase, substring) in checklist section headings (core/checklist.md, modules/*/checklist.md)
# and in layer-contents subsection headings — recipes.json checklist_always, checklist_must, layer_words, layer_generic.
# A Russian heading containing the Russian stem must contain the English word after translation.
_PW = "word in checklist / layer-contents headings (lowercase substring; tools/context/recipes.json)"
term("pack.word.security", "security", "безопасн", where=_PW + ": security sections — E items always mandatory in a pack")
term("pack.word.agent-actions", "agent actions", "действия агента", where=_PW + ": core/checklist.md «## Agent actions» — always mandatory")
term("pack.word.layers", "layers", "слои", where=_PW + ": «Layers and code placement» — generic, not a section of one layer")
term("pack.word.error", "error", "ошибк", where=_PW)
term("pack.word.data", "data", "данн", where=_PW)
term("pack.word.query", "quer", "запрос", where=_PW + ": «Queries and models»")
term("pack.word.transaction", "transaction", "транзакц", where=_PW)
term("pack.word.test", "test", "тест", where=_PW)
term("pack.word.check", "check", "проверк", where=_PW)
term("pack.word.formatting", "formatting", "оформлен", where=_PW)
term("pack.word.code-form", "code form", "форма кода", where=_PW)
term("pack.word.domain", "domain", "домен", where=_PW + ": layer domain")
term("pack.word.types", "types", "типы", where=_PW + ": layer domain")
term("pack.word.core", "core", "ядро", where=_PW + ": layers domain, infrastructure")
term("pack.word.packages", "packages", "пакеты", where=_PW + ": layer infrastructure")
term("pack.word.infrastructure", "infrastructure", "инфраструктур", where=_PW + ": layer infrastructure")
term("pack.word.entry", "entry", "вход", where=_PW + ": layer entrypoint («## Entry»)")
term("pack.word.concurrency", "concurren", "конкурентн", where=_PW + ": layer workflow")
term("pack.word.container", "container", "контейнер", where=_PW + ": layer registration")
term("pack.word.config", "config", "конфиг", where=_PW + ": layer registration")
# pack.py: references in checklist items to conventions/style items and sections — `refs.item`, `refs.items`, `refs.quote`
term("selfcheck.ph.container", "<PHP-container>", "<PHP-контейнер>",
     where="placeholder in module.json commands of modules php/laravel and their SDK modules; substituted by tools/selfcheck/selfcheck.py (--container)")

# --- area C1: tools/modules, map, guard, sdk-ref, module.json ---
# read from md (tools/modules/manifest.py, check.py)
term("modules.contract_version", "Contract version", "Версия контракта",
     where="core/modules.md, line «Contract version: **0.14**» (bold number right after the colon)")
term("modules.slots", "Slots", "Слоты", where="core/modules.md, section heading «## Slots» (the slot table follows it)")
term("modules.assembly.layers", "layers", "слои",
     where="core/modules.md «## Slots» table, column «assembly» value; module.json declares.<slot>.assembly")
term("modules.assembly.replace", "replace", "замена",
     where="core/modules.md «## Slots» table, column «assembly» value; module.json declares.<slot>.assembly")
term("modules.missing.error", "error", "ошибка",
     where="core/modules.md «## Slots» table, column «missing» (нет слота) — whole cell value for a mandatory slot")
term("contract.core_roles", "Core roles", "Роли ядра",
     where="core/contract.md, line with <a id=\"chain\">: «Core roles: `analyst`, `architect`, … — …» (backticked names)")
term("contract.levels", "Levels", "Уровни",
     where="core/contract.md, line with <a id=\"chain\">: «Levels …: `program` — «…», `critic` — «…», `none` — «…»»")
term("modules.overridable", "overridable by a module", "переопределяется модулем",
     where="rule line with <a id> in core/approaches/module md: marks a rule a module may override (overrides)")
# placeholders in module.json commands, substituted by scripts (runtime.py, map.py, selfcheck.py, metrics.py)
term("placeholder.project", "<project root>", "<корень проекта>",
     where="module.json slot commands; substituted by tools/modules/runtime.py, tools/map/map.py, tools/selfcheck/selfcheck.py, tools/models/metrics.py")
term("placeholder.action", "<action>", "<действие>",
     where="module.json runtime.install commands; substituted by tools/modules/runtime.py (install|uninstall)")
term("placeholder.base", "<base>", "<база>", where="module.json lint/verify commands; substituted by tools/selfcheck/selfcheck.py")
term("placeholder.key", "<key>", "<ключ>", where="module.json verify.commands; substituted by tools/selfcheck/selfcheck.py")
term("placeholder.test", "<test>", "<тест>", where="module.json verify.test command: the test name; substituted by tools/selfcheck/selfcheck.py prefix")
term("placeholder.test_dir", "<test dir>", "<папка теста>",
     where="module.json verify.test command: the bug test's folder from the project root; substituted by tools/selfcheck/selfcheck.py prefix")
term("placeholder.test_file", "<test file>", "<файл теста>",
     where="module.json verify.test command: the bug test's file from the project root; substituted by tools/selfcheck/selfcheck.py prefix")
term("placeholder.integration_p", "<integration p>", "<параллельность интеграции>",
     where="module.json verify.integration command: packages at once, selfcheck.integration_p of .jdi/settings.json (1); substituted by tools/selfcheck/selfcheck.py")
term("placeholder.sub", "<subproject>", "<подпроект>",
     where="module.json lint/affected commands; substituted by tools/selfcheck/selfcheck.py")
term("command.or", "# or:", "# или:", where="module.json commands: «main  # or: fallback» — read by tools/selfcheck/selfcheck.py fallback()")
# printed by these scripts and matched by other scripts
term("modules.findings", "findings:", "находок:",
     where="last line of tools/modules/check.py «modules: N; contract X, slots N; findings: N» — probe.py, lint-proof/business.py")
term("slots.no_stack", "(no stack module)", "(без модуля стека)",
     where="tools/modules/slots.py table title suffix — probe.py, lint-proof/business.py, lint-proof/directions.py")
term("slots.none", "— none", "— нет",
     where="tools/modules/slots.py table row value of an unfilled slot «| `slot` | — none: … | |» — probe.py, lint-proof/business.py, directions.py")
term("guard.stop", "[stop", "[стоп",
     where="tools/guard/guard.py reason tag «[stop <id>, <where>]» — modules/opencode/plugin/guard.js, lint-proof/opencode.py")

# --- area C2: lint, stack modules (go, php, laravel, gosdk-github, SDK modules) ---
# lint.py remainder heading — `real.lint_rest`; RULES.md header row — lint.py takes the row above `|---` (any language)
term("lint.files", "files", "файлов",
     where="summary lines `gocheck: files: N; findings: N` (gocheck), `silence: files: N; findings: N` (tools/lint/diff_silence.py); "
           "parsed by modules/go/lint/engine.py finished(), maintain/tools/check/lint-rules.py, lint-proof go.py/silence.py")
# «findings» in the same summary lines — `real.findings`
term("lint.go.no_changed", "no changed .go files", "изменённых .go нет",
     where="modules/go/lint/engine.py output `gocheck: no changed .go files` (--base, nothing changed); finished() parses it")
term("lint.go.broken", "project code does not compile", "код проекта не компилируется",
     where="modules/go/lint/engine.py output `project code does not compile: <pkgs> — project problem; …`; remainder_notes() parses it; "
           "quoted in tools/lint/README.md")
term("lint.go.project_problem", "project problem", "проблема проекта",
     where="same line as lint.go.broken: `… — project problem`")
term("lint.php.no_changed", "no changed PHP files", "нет изменённых PHP-файлов",
     where="modules/php/lint/engine.py output `no changed PHP files in <sub> relative to <base>`; finished() parses it")
term("lint.php.stand_key", "<framework stand>", "<стенд фреймворка>",
     where="key of the framework stand in modules/php/lint/.php-containers.json (developer-local, not in git)")

# --- area D1/D2: maintain/tools/check ---
# D2: examples.py — labels of parts in code blocks of rules (`// bad` … `// good`, text after the label is a comment)
_EX = "first comment line of a code block part in a rule item with <a id> (modules/*/checklist.md, conventions, structure…): `// bad` / `// good`"
term("examples.bad", "bad", "плохо", "неправильно", where=_EX)
term("examples.good", "good", "хорошо", "правильно", where=_EX)
# D2: tables.py — journals stay Russian; English accepted
term("tables.date", "Date", "Дата", where="maintain/decisions-log.md table header, first column (journal stays Russian)")
term("tables.order", "**Order", "**Порядок", where="maintain/backlog.md paragraph «**Порядок…» listing open rows (journal stays Russian)")
term("tables.closed", "closed", "закрыт", "закрыта", "закрыто", "закрыты",
     where="maintain/backlog.md paragraph «**Порядок…»: the mark of an id with no row left (journal stays Russian)")
# D2: limits.py — phrases matched by the regexes of maintain/tools/check/limits.json (the number is the checked value);
# translators: keep the English phrase exactly (number and wording), otherwise the registry reports the source as rewritten
_LIM = "phrase matched by maintain/tools/check/limits.json; "
term("limits.session", "more than ~250K tokens", "больше ~250 тыс. токенов",
     where=_LIM + "approaches/process/role-chain.md (session restart)")
term("limits.finish", "agent context under ~300K tokens", "контексте агента меньше ~300 тыс. токенов",
     where=_LIM + "approaches/process/planning.md (finishing a stopped agent)")
term("limits.rounds", "up to 3 rounds", "до 3 кругов", "не больше 3 кругов",
     where=_LIM + "README.md, approaches/process/planning.md, role-chain.md; also «no more than 3 rounds»")
term("limits.rounds_limit", "**Limit — 3 rounds**", "**Предел — 3 круга**", where=_LIM + "core/principles.md (source)")
term("limits.devs", "up to 3 developers in parallel", "до 3 разработчиков параллельно", "до 3 параллельных разработчиков",
     where=_LIM + "README.md, skills/jdi/SKILL.md description; also «up to 3 parallel developers»")
term("limits.devs_source", "No more than 3 developers at a time", "Не больше 3 разработчиков одновременно",
     where=_LIM + "approaches/process/planning.md (source)")
term("limits.devs_refactor", "in `refactor`/`migrate` modes — up to 5", "в режимах `refactor`/`migrate` — до 5",
     where=_LIM + "approaches/process/planning.md (source); README.md/skills/jdi: «refactoring and migration — up to 5»")
term("limits.short_files", "up to 3 files", "до 3 файлов", where=_LIM + "approaches/process/role-chain.md (short path)")
term("limits.subagent", "Summary to the orchestrator — no longer than 15 lines", "Итог оркестратору — не длиннее 15 строк",
     where=_LIM + "approaches/process/subagent.md (source); review.md «in the `/jdi` chain — no longer than 15 lines»; "
     "maintain/tools/ab/prompts.md «answer — up to 15 lines»")
term("limits.function", "Function/method longer than ~50 lines", "Функция/метод длиннее ~50 строк",
     where=_LIM + "approaches/process/review-tags.md; core/style.md «longer than ~50 lines — `function-too-long`»")
term("limits.class", "Class/file longer than ~500 lines", "Класс/файл длиннее ~500 строк",
     where=_LIM + "approaches/process/review-tags.md; core/style.md «longer than ~500 lines — `class-too-long`»")
term("limits.metrics", "degradation more than +30%", "ухудшение больше +30%", where=_LIM + "README.md (metrics summary)")
term("limits.gocache", "cleans it above 25 GB", "очищает его сверх 25 ГБ", where=_LIM + "maintain/tools/ab/prompts.md (Go cache)")
term("limits.growth", "grew by more than 5 % and more than 1 000 tokens", "выросла больше чем на 5 % и больше чем на 1 000 токенов",
     where=_LIM + "maintain/workshop/checks.md (role load growth, roles.py)")
term("limits.map_index", "index — up to 60 lines", "индекс — до 60 строк",
     where=_LIM + "tools/map/README.md, tools/map/map.py docstring, approaches/process/code-navigation.md («# index, up to 60 lines»)")
term("limits.map_section", "section — up to 150", "раздел — до 150",
     where=_LIM + "tools/map/README.md, map.py docstring, code-navigation.md («# section, up to 150 lines»)")
term("limits.brief", "brief <project>  — up to 8 lines", "brief <проект>  — до 8 строк",
     where=_LIM + "tools/journal/journal.py docstring; tools/resume/resume.py «`journal.py brief`, up to 8 lines»")
# D1: tags, refs, mirror, roles, coverage, links, packs, lint-rules
term("tags.security_catalog", "## Security tag catalog", "## Каталог тегов безопасности",
     where="approaches/process/security.md and modules/*/security.md: heading of the security tag catalog table "
           "(maintain/tools/check/tags.py, coverage.py)")
term("tags.tag", "tag", "тег", "тега", "тегом",
     where="any rule md: explicit mention of one review tag «tag `x-y`» (hyphenated tag in backticks right after the word, "
           "first letter in any case; tags.py)")
term("tags.tags", "tags", "теги",
     where="any rule md: explicit mention of several review tags «tags `x-y`, `z-w`» (tags.py)")
term("tags.or", "or", "или", where="tag mention lists «tag `a-b` or `c-d`» (tags.py)")
term("refs.and", "and", "и",
     where="lists in references and mentions: «tags `a-b` and `c-d`», «`file.md` items 3 and 4», «Steps 1 and 2», "
           "«except `a.md` and `b.md`» (tags.py, refs.py, mirror.py, roles.py)")
term("refs.item", "item", "п.",
     where="any md: reference to a numbered item «`file.md` item 12»; lint/RULES.md source column «`checklist.md` item 3» "
           "(refs.py, lint-rules.py)")
term("refs.items", "items", "пп.", where="any md: «`file.md` items 3, 4» (refs.py)")
term("refs.step", "Step", "Шаг",
     where="skills/*/SKILL.md step headings «## Step N — Title»; references «`file.md`, Step N» "
           "(refs.py, mirror.py; first letter case-insensitive in references)")
term("refs.steps", "Steps", "Шаги",
     where="references «`file.md`, Steps 1–3»; agents/jdi-*.md run line «SKILL.md`, Steps 1–4», «`cases` — Steps 0–2» (refs.py, mirror.py)")
term("refs.quote", "\"…\"", "«…»",
     where="section/phrase/step names in references: «`file.md`, \"Section\"», «slot `x` (`k`), \"Section\"», «Steps \"Rules\"»; "
           "refs.py and mirror.py accept «…», “…” and \"…\"")
term("mirror.step_cases", "Step", "Шага", "Шагу", "Шагом", "Шагам", "Шагах", "Шаге", "Шагов",
     where="agents/jdi-*.md: inflected Russian «Шагу 2a» etc. (mirror.py); English uses Step/Steps")
term("mirror.run", "Follow", "Выполни",
     where="agents/jdi-*.md: the line «Follow `{DF}/skills/<name>/SKILL.md`, Steps …» naming the agent's skill (mirror.py)")
term("roles.except", "except", "кроме",
     where="role md (skills, agents and what they read): «except `a.md` and `b.md`» — files right after it are not a load; "
           "write «except `x`», not «except for `x`» (roles.py)")
term("roles.trigger", "if the change touches", "если правка задевает",
     where="role md: list of triggers «if the change touches `x.md`, …» up to the end of the sentence — not a load (roles.py)")
term("roles.not_read", "not read", "не чита",
     where="role md: «`x.md` — reviewer material, you do not read it in full» in the same clause after the file — not a load; "
           "write «not read» (not «don't read»; roles.py; Russian matches «не читаешь»/«не читается»)")
term("roles.not_for", "not for", "не для", where="role md: «not for `x.md`» before the file — not a load (roles.py)")
term("roles.slot", "slot", "слот",
     where="any md: «slot `checklist`», «slots `a`, `b`», «slot `patterns` (`cache`)» — a load of the slot's files "
           "(roles.py, refs.py, coverage.py; any word ending allowed)")
term("links.project", "<project>", "<проект>", where="any md: path prefix «<project>/.jdi/framework/…» (links.py, roles.py)")
term("coverage.core_label", "core", "ядро",
     where="md link label «core [#x](…)» (when a rule moves to a module the label becomes «backend [#x](…)»; coverage.py)")
term("rules.module", "module", "модуль",
     where="modules/*/lint/RULES.md section headings «## Go, module `go`», «## PHP, module `laravel`» (lint-rules.py)")
term("rules.rule_col", "Rule", "Правило", where="modules/*/lint/RULES.md table header, first column «| Rule |» (lint-rules.py)")
term("rules.allowed", "allowed", "разрешено",
     where="modules/*/lint/RULES.md cases column and case names in lint-proof/go.py, php.py, silence.py: a case starting with "
           "«allowed» is not a violation (lint-rules.py)")

# --- area F: direction verify.py, maintain/tools/ab, probe, real_projects ---
# business: task result files {TASKS}/<key>/{sources,market,competitors,unit-economics,conclusions}.md
# (templates modules/business/results/*.md, rules modules/business/results/README.md; modules/business/verify.py,
# maintain/tools/probe/market/recount.py). Columns are matched by the start of the header, case-insensitive.
_BCOL = "business table column header, matched as prefix (modules/business/results/README.md, results/*.md templates)"
term("business.col.source", "source", "источник", where=_BCOL + ": market.md, competitors.md, unit-economics.md, sources.md")
term("business.col.link", "link", "ссылка", where=_BCOL + ": results/sources.md")
term("business.col.date", "date", "дата", where=_BCOL + ": results/sources.md and data tables")
term("business.col.interest", "interest", "заинтерес", where=_BCOL + ": results/sources.md «interest» (conflict of interest: «no» or what)")
term("business.col.unit", "unit", "ед", where=_BCOL + ": results/unit-economics.md «unit» column")
term("business.col.share", "share", "доля", where=_BCOL + ": «share, %» in results/market.md, results/competitors.md")
term("business.col.growth", "growth", "рост", where=_BCOL + ": «growth, %» in results/market.md")
term("business.col.metric", "metric", "показатель", where=_BCOL + ": first column of results/unit-economics.md (and growth table)")
term("business.col.value", "value", "значение", where=_BCOL + ": results/unit-economics.md «value»")
term("business.row.total", "total", "итого", where="business share table: last row label (results/market.md, results/competitors.md)")
term("business.ref.calc", "calc", "расчёт", where="business «source» cell value: computed from other rows (results/README.md #source)")
_BROW = "business unit-economics row label, matched as prefix (results/README.md #unit, results/unit-economics.md)"
term("business.row.revenue", "revenue", "выручка", where=_BROW)
term("business.row.cogs", "cogs", "себестоимость", where=_BROW + " (cost of goods sold)")
term("business.row.margin", "margin", "маржа", where=_BROW + ": «margin, %»")
term("business.row.lifetime", "lifetime", "срок", where=_BROW + ": «lifetime, months»")
term("business.row.payback", "payback", "окупаемость", where=_BROW + ": «payback, months»")
term("business.row.check", "average check", "средний чек", where=_BROW + " (physical point, results/unit-economics-point.md)")
term("business.row.sales", "sales per day", "продаж в день", where=_BROW + " (physical point)")
term("business.row.days", "working days", "рабочих дней", where=_BROW + " (physical point): «working days, per month»")
term("business.row.variable", "variable costs", "переменные", where=_BROW + " (physical point): «variable costs, % of revenue»")
term("business.row.fixed", "fixed costs", "постоянные", where=_BROW + " (physical point): «fixed costs, per month» — rent, payroll incl. owner, utilities")
term("business.row.contribution", "contribution margin", "маржинальный доход", where=_BROW + " (physical point)")
term("business.row.profit", "operating profit", "операционная прибыль", where=_BROW + " (physical point)")
term("business.row.breakeven", "break-even", "точка безубыточности", where=_BROW + " (physical point): «break-even, sales per day»")
term("business.row.capex_payback", "capex payback", "окупаемость вложений", where=_BROW + " (physical point): «capex payback, months»")
term("business.row.capex", "capex", "вложения", where=_BROW + " (physical point): fit-out and equipment")
term("business.row.rampup", "ramp-up", "выход на план", where=_BROW + " (physical point): «ramp-up, months» — no profit until then")
term("business.col.pessimistic", "pessimistic", "пессимист", where=_BCOL + ": scenario table, results/unit-economics*.md")
term("business.col.base", "base", "базов", where=_BCOL + ": scenario table")
term("business.col.optimistic", "optimistic", "оптимист", where=_BCOL + ": scenario table")
term("business.col.driver", "driver", "драйвер", where=_BCOL + ": first column of the sensitivity table")
term("business.col.change", "change", "изменение", where=_BCOL + ": «change, %» of the sensitivity table")
term("business.col.level", "level", "уровень", where=_BCOL + ": first column of the market sizing table (TAM, SAM, SOM)")
term("business.col.method", "method", "метод", where=_BCOL + ": market sizing table «method»: top-down | bottom-up")
term("business.method.top_down", "top-down", "сверху", where="business market sizing «method» cell")
term("business.method.bottom_up", "bottom-up", "снизу", where="business market sizing «method» cell")
term("business.col.gap", "gap", "расхождение", where=_BCOL + ": «gap, %» of a bottom-up row against top-down")
term("business.col.format", "format", "формат", where=_BCOL + ": competitor positioning table, results/competitors.md")
term("business.row.others", "others", "прочие", where="business competitor share table: the rest of the market")
term("business.stale", "stale", "устарел", where="business source or table row mark `stale: <reason>` — older than the data age on purpose")
_BREP = "business conclusions.md (results/conclusions.md template; results/README.md #report)"
term("business.report.period", "Period:", "Период:", where=_BREP + ": scope line")
term("business.report.geo", "Geography:", "География:", where=_BREP + ": scope line")
term("business.report.currency", "Currency:", "Валюта:", where=_BREP + ": scope line")
term("business.report.answer", "Answer:", "Ответ:", where=_BREP + ": the answer line — go / no-go / go if, and what it rests on")
term("business.section.findings", "Findings", "Выводы", where=_BREP + ": section heading (prefix)")
term("business.section.assumptions", "Assumptions", "Допущения", where=_BREP + ": section heading (prefix), items `A<n>.`")
term("business.confidence", "confidence", "уверенность", where=_BREP + ": each finding ends «confidence: high | medium | low»")
term("business.conf.high", "high", "высокая", where=_BREP + ": confidence level")
term("business.conf.medium", "medium", "средняя", where=_BREP + ": confidence level")
term("business.conf.low", "low", "низкая", where=_BREP + ": confidence level")
term("business.data_age", "Data age", "Давность данных", where="line `Data age: <N> months` in task requirements.md "
     "(modules/business/sources.md #fresh, analyst)")
term("business.months", "months", "мес", where="unit after the number: modules/business/sources.md `<a id=\"fresh\"></a>… **24** months`, "
     "requirements.md `Data age: 24 months`")
# product prd.md (template modules/product/results/prd.md; modules/product/verify.py)
_PRD = "product prd.md (modules/product/results/prd.md, checklist.md, examples/prd.md)"
term("prd.section.goals", "Goals", "Цели", where=_PRD + ": section heading `## Goals` with `- G<n>: …`")
term("prd.goal", "Goal:", "Цель:", where=_PRD + ": story line `Goal: G1[, G2]`")
term("prd.priority", "Priority:", "Приоритет:", where=_PRD + ": story line `Priority: Must|Should|Could|Won't`")
term("result.section.criteria", "Acceptance criteria", "Критерии приёмки",
     where="tools/guard/result.py: mandatory section of requirements.md (approaches/process/analysis.md, format)")
term("req.subject", "Subject", "Предмет", where="line `Subject: system | other` in requirements.md of a chain without `code` when "
     "slot `chain.system-step` is filled (approaches/process/analysis.md, format; role-chain.md#system-step); tools/guard/result.py")
term("req.subject.system", "system", "система", where="value of `Subject:` — the task describes a future system (role-chain.md#system-step)")
term("req.subject.other", "other", "другое", where="value of `Subject:` — anything else (role-chain.md#system-step)")
term("design.mode", "Mode", "Режим", where="design.md line `Mode: concept` of the architect's concept mode (planning.md#concept); "
     "tools/guard/result.py: design.md only, concept sections")
term("result.not-checked", "Not checked", "Не проверено", where="line `Not checked: <what and the risk>` ending a role result and "
     "result.md (core/principles.md#not-checked); tools/guard/result.py: missing in the answer's last lines — cut off")
term("result.spend-none", "spend not measured", "расход не измерен", where="result.md usage line without `usage.md` "
     "(skills/jdi/SKILL.md, Phase 7; tools/usage/session.py prints the English form); tools/guard/result.py final")
term("result.unfinished", "not finished", "не завершена", "не завершено", "не закончена", "не закончено",
     where="result.md of a stopped task (role-chain.md, «cut off»: «not finished, done: …»); tools/guard/result.py final: "
     "plan rows not done are allowed")
term("prd.criteria", "Acceptance criteria:", "Критерии приёмки:", where=_PRD + ": story line, list follows")
term("prd.section.problem", "Problem", "Проблема", where=_PRD + ": section heading (prefix), lines `Evidence:`, `Why now:`")
term("prd.evidence", "Evidence:", "Доказательства:", "Данные:", where=_PRD + ": line in «Problem»")
term("prd.why_now", "Why now:", "Почему сейчас:", where=_PRD + ": line in «Problem»")
term("prd.metric", "metric:", "метрика:", where=_PRD + ": goal line part")
term("prd.baseline", "baseline:", "база:", "сейчас:", where=_PRD + ": goal line part")
term("prd.target", "target:", "целевое:", where=_PRD + ": goal line part")
term("prd.window", "window:", "окно:", where=_PRD + ": goal line part (when measured)")
term("prd.section.guardrails", "Guardrails", "Защитные метрики", where=_PRD + ": section heading (prefix)")
term("prd.section.out", "Out of scope", "Вне рамок", where=_PRD + ": section heading (prefix)")
term("prd.section.analytics", "Analytics", "Аналитика", where=_PRD + ": section heading (prefix), events")
term("prd.section.ux", "UX", "Интерфейс", where=_PRD + ": section heading (prefix), line `Design:`")
term("prd.design", "Design:", "Дизайн:", "Макет:", where=_PRD + ": line in «UX»: link or `none: <reason>`")
term("prd.section.nfr", "Non-functional", "Нефункциональные", where=_PRD + ": section heading (prefix)")
term("prd.section.risks", "Assumptions & risks", "Допущения и риски", where=_PRD + ": section heading (prefix)")
term("prd.section.questions", "Open questions", "Открытые вопросы", where=_PRD + ": section heading (prefix)")
term("prd.proposed", "(proposed)", "(предложено)", where="product prd.md, task.md: a threshold not from requirements/answers/spec")
# docs, data, marketing, research, book forms (modules/<dir>/results/*.md, examples/; modules/<dir>/verify.py)
term("docs.section.files", "Files", "Файлы", where="docs.md section `## Files` (modules/docs/results/docs.md)")
term("docs.reader", "Reader:", "Читатель:", where="docs.md line `Reader: <who, and what they can do after reading>` (modules/docs/results/docs.md)")
term("docs.platforms", "Platforms:", "Платформы:", where="docs.md line `Platforms: <OS, shell>` (modules/docs/results/docs.md)")
term("docs.install", "Install", "Установка", where="docs readme: section heading (prefix) required for type `readme`")
term("docs.usage", "Usage", "Использование", where="docs readme: section heading (prefix) required for type `readme`")
_KIND = "docs document of a kind (modules/docs/results/<kind>.md; verify.py KINDS): section heading (prefix)"
term("docs.kind.context", "Context", "Контекст", where=_KIND + ", adr")
term("docs.kind.options", "Considered options", "Рассмотренные варианты", "Варианты", where=_KIND + ", adr — 2 or more list items")
term("docs.kind.decision", "Decision outcome", "Решение", where=_KIND + ", adr")
term("docs.kind.consequences", "Consequences", "Последствия", where=_KIND + ", adr")
term("docs.kind.means", "What it means", "Что значит", "Что означает", where=_KIND + ", runbook")
term("docs.kind.diagnose", "Diagnose", "Диагностика", where=_KIND + ", runbook")
term("docs.kind.mitigate", "Mitigate", "Устранение", "Смягчение", where=_KIND + ", runbook")
term("docs.kind.escalate", "Escalate", "Эскалация", where=_KIND + ", runbook")
term("docs.kind.impact", "Impact", "Влияние", where=_KIND + ", postmortem")
term("docs.kind.timeline", "Timeline", "Хронология", where=_KIND + ", postmortem — UTC in the heading")
term("docs.kind.causes", "Causes", "Причины", where=_KIND + ", postmortem")
term("docs.kind.actions", "Action items", "Действия", "Задачи", where=_KIND + ", postmortem — table Owner, Due, Tracker")
term("docs.kind.access", "Access", "Доступ", where=_KIND + ", onboarding (after a stage number)")
term("docs.kind.first_task", "First task", "Первая задача", where=_KIND + ", onboarding (after a stage number)")
term("docs.status", "Status:", "Статус:", where="docs adr: line `Status: <status> — <YYYY-MM-DD>`")
term("docs.owner", "Owner:", "Владелец:", where="docs runbook, onboarding: line `Owner: <team>`")
term("docs.checked", "Last checked:", "Последняя проверка:", "Проверено:", where="docs runbook, onboarding: `Last checked: <YYYY-MM-DD>`")
term("docs.goal", "Goal:", "Цель:", where="docs onboarding: line `Goal: <what the reader can do at the end>`")
term("docs.col.owner", "Owner", "Владелец", where="docs postmortem: «Action items» column")
term("docs.col.due", "Due", "Срок", where="docs postmortem: «Action items» column")
term("docs.col.tracker", "Tracker", "Трекер", "Задача", where="docs postmortem: «Action items» column")
_DATA = "data report.md (modules/data/results/report.md, examples/report.md)"
term("data.period", "Period:", "Период:", where=_DATA + ": line")
term("data.sample", "Sample:", "Выборка:", where=_DATA + ": line")
term("data.col.metric", "metric", "метрика", where=_DATA + ": table header `metric | value | script`")
term("data.col.value", "value", "значение", where=_DATA + ": table header `metric | value | script`")
term("data.col.script", "script", "скрипт", where=_DATA + ": table header `metric | value | script`")
term("data.answer", "Answer:", "Ответ:", where=_DATA + ": line before the sections — the answer first")
term("data.so_what", "So what:", "Что делать:", where=_DATA + ": line — the action the answer implies")
term("data.confidence", "Confidence:", "Уверенность:", where=_DATA + ": line `Confidence: high | medium | low (<why>)` (levels — business.conf.*)")
term("data.partial", "partial", "неполн", where=_DATA + ": «Period:» mark of an incomplete period")
term("data.section.definitions", "Definitions", "Определения", where=_DATA + ": section, table `metric | formula | unit | grain`")
term("data.section.reconciliation", "Reconciliation", "Сверка", where=_DATA + ": section, table `check | value | expected | script`")
term("data.section.findings", "Findings", "Выводы", where=_DATA + ": section — every number is a value of the tables")
term("data.col.check", "check", "проверка", where=_DATA + ": «Reconciliation» table header")
term("data.col.expected", "expected", "ожидается", where=_DATA + ": «Reconciliation» table header")
term("data.reproduce", "Reproduce:", "Воспроизведение:", "Воспроизвести:", where=_DATA + ": line — snapshot, hash (jira-reports verify.py: time, board, JQL, sha256)")
term("data.section.limitations", "Limitations", "Ограничения", where=_DATA + ": section (jira-reports verify.py: `changelog_incomplete` named)")
_MKT = "marketing copy.md (modules/marketing/results/copy.md, examples/copy.md)"
term("marketing.section.brief", "Brief", "Бриф", where=_MKT + ": section `## Brief` (table `channel | limit, chars`, line `Labels:`)")
term("marketing.section.facts", "Facts", "Факты", where=_MKT + ": section `## Facts` (table, 2nd column — value)")
term("marketing.section.text", "Text", "Текст", where=_MKT + ": sections `## Text — <channel>`")
term("marketing.labels", "Labels:", "Пометки:", where=_MKT + ": brief line `Labels: a, b` or `Labels: none`")
term("marketing.none", "none", "нет", where=_MKT + ": `Labels: none`")
term("marketing.key_message", "Key message:", "Ключевое сообщение:", where=_MKT + ": brief line")
term("marketing.benefit", "Benefit:", "Выгода:", where=_MKT + ": brief line")
term("marketing.rtb", "Reason to believe:", "Почему верить:", where=_MKT + ": brief line (a fact from «Facts»)")
term("marketing.cta", "CTA:", "Призыв:", where=_MKT + ": brief line, one action")
term("marketing.ad_marking", "Ad marking:", "Маркировка:", where=_MKT + ": brief line `<jurisdiction>, own | paid, <label>`")
term("marketing.paid", "paid", "платн", where=_MKT + ": `Ad marking:` value (prefix) — paid placement needs a label")
term("marketing.col.link", "CTA link", "ссылка", where=_MKT + ": brief table 3rd column: URL with utm_ or `none: <reason>`")
_RES = "research.md (modules/research/results/research.md, examples/research.md)"
term("research.section.sources", "Sources", "Источники", where=_RES + ": section `## Sources`, lines `- [S<n>] … — YYYY-MM(-DD)`")
term("research.section.comparison", "Comparison", "Сравнение", where=_RES + ": section `## Comparison` with the fact table")
term("research.section.criteria", "Criteria", "Критерии", where=_RES + ": section `## Criteria`: line `Decision rule:`, table with «weight» columns")
term("research.decision_rule", "Decision rule:", "Правило выбора:", where=_RES + ": line in «Criteria»")
term("research.col.weight", "weight", "вес", where=_RES + ": «Criteria» table column header (prefix), one per scenario")
term("research.row.version", "version", "верси", where=_RES + ": «Comparison» row label (prefix) — the version compared")
term("research.section.findings", "Findings", "Выводы", where=_RES + ": section `## Findings`, each item with «confidence: …»")
term("research.kind", "kind:", "вид:", where=_RES + ": source line mark `kind: official | maintainer | independent | vendor about itself`")
term("research.not_found", "Not found:", "Не найдено:", where=_RES + ": line under the «Comparison» table when a cell is «—»")
term("research.searched", "Searched:", "Искали:", where=_RES + ": part of the «Not found:» line — queries, where, date")
term("research.conditions", "Conditions:", "Условия:", where=_RES + ": line under the «Comparison» table when a row is a measurement")
term("research.stale", "stale", "устарел", where=_RES + ": source line mark `stale: <reason>` — older than the data age on purpose")
_LEG = "legal-review.md (modules/legal/results/legal-review.md, examples/legal-review.md)"
term("legal.disclaimer", "Not a substitute for a lawyer", "Не замена юриста", where=_LEG + ": first line after the title, a quote")
term("legal.party", "Party:", "Сторона:", where=_LEG + ": line")
term("legal.type", "Contract type:", "Тип договора:", where=_LEG + ": line, before norms are applied")
term("legal.jurisdiction", "Jurisdiction:", "Юрисдикция:", where=_LEG + ": line")
term("legal.section.summary", "Summary", "Резюме", where=_LEG + ": section, key risks with «rating:»")
term("legal.section.points", "Points", "Пункты", where=_LEG + ": section, table `point | where | …`")
term("legal.section.risks", "Risks", "Риски", where=_LEG + ": section, numbered `N. <risk> — <clause> — rating: …`")
term("legal.section.proposals", "Proposals", "Предложения", where=_LEG + ": section, table `risk | clause | … | priority | fallback`")
term("legal.rating", "rating:", "оценка:", where=_LEG + ": `rating: high | medium | low` (levels — business.conf.*)")
term("legal.prio.must", "deal-breaker", "критично", where=_LEG + ": proposal priority")
term("legal.prio.important", "important", "важно", where=_LEG + ": proposal priority")
term("legal.prio.nice", "nice", "желательно", where=_LEG + ": proposal priority")
term("legal.none", "none", "нет", where=_LEG + ": «where» cell of a point absent from the document")
_LPT = _LEG + ": «Points» table row (prefix)"
for _k, _en, _ru in (("parties", "Parties", "Стороны"), ("subject", "Subject", "Предмет"), ("term", "Term", "Срок"),
                     ("payment", "Payment", "Оплата"), ("acceptance", "Acceptance", "Приёмка"),
                     ("warranty", "Warranty", "Гарантия"), ("liability", "Liability", "Ответственность"),
                     ("cap", "Liability cap", "Предел ответственности"), ("confidentiality", "Confidentiality", "Конфиденциальность"),
                     ("force", "Force majeure", "Форс-мажор"), ("ip", "Intellectual property", "Интеллектуальная собственность"),
                     ("pdn", "Personal data", "Персональные данные"), ("termination", "Termination", "Расторжение"),
                     ("disputes", "Disputes", "Споры"), ("law", "Governing law", "Применимое право"),
                     ("language", "Language", "Язык"), ("notices", "Notices and amendments", "Уведомления и изменения"),
                     ("assignment", "Assignment", "Уступка")):
    term(f"legal.point.{_k}", _en, _ru, where=_LPT)
_BOOK = "book-plan.md (modules/book/results/book-plan.md, examples/book-plan.md)"
term("book.section.chapters", "Chapters", "Главы", where=_BOOK + ": section `## Chapters`, table `# | chapter | file | words from | words to`")
term("book.section.glossary", "Glossary", "Глоссарий", where=_BOOK + ": section `## Glossary`, table `term | do not write | definition`")
term("book.kind", "Kind:", "Вид:", where=_BOOK + ": line `Kind: book | course`")
term("book.course", "course", "курс", where=_BOOK + ": `Kind:` value — chapters need an exercise with an expected result")
term("book.prereq", "Prerequisites:", "Подготовка:", where=_BOOK + ": line")
term("book.env", "Environment:", "Окружение:", where=_BOOK + ": line — OS, terminal, versions and their variants")
term("book.style", "Style:", "Стиль:", where=_BOOK + ": line — addressing the reader, level, sentence length")
term("book.planned", "planned", "план", where=_BOOK + ": «status» cell (prefix) — chapter not written yet, its file may be absent")
term("book.exercise", "Exercise", "Упражнение", where="book chapter of a course: section heading (prefix)")
term("book.expected", "Expected result:", "Ожидаемый результат:", where="book chapter of a course: line in the exercise")
# maintain/tools/ab/prompts.md sections and placeholders (read by maintain/tools/ab/ab.py, seeded.py)
_ABP = "maintain/tools/ab/prompts.md"
term("ab.section.summary", "## Summary", "## Итог", where=_ABP + ": section after the agent prompt blocks (ab.py agent_inputs cuts here)")
term("ab.section.seeded", "## Seeded violations set", "## Набор с заложенными нарушениями",
     where=_ABP + ": section heading (seeded.py takes the first ``` block after it); heading may continue after the words")
term("ab.ph.path", "<path>", "<путь>", where=_ABP + ": placeholder in the seeded prompt block")
term("ab.ph.stack", "<stack>", "<стек>", where=_ABP + ": placeholder in the seeded prompt block")
# tools/lint/lint.py output read by maintain/tools/real_projects.py (owner — lint area: print exactly the English form)
term("real.lint_rest", "Remaining — check by eye", "Остаток — проверить глазами",
     where="tools/lint/lint.py: heading of the last block of its output (end of the run); real_projects.py treats it as «run finished»")
term("real.findings", "findings", "находок", where="summary lines `routes: … findings: N` (modules/laravel/lint/php_routes.py), "
     "`gocheck:`/`silence: files: N; findings: N`; real_projects.py skips the routes summary when collecting notes")

# design.md headings — verbatim (approaches/process/planning.md, «design.md format»); tools/guard/result.py, tools/plan/plan.py
_DES = "design.md heading (approaches/process/planning.md, «design.md format»; result.py: unknown heading; plan.py: `design:` refs)"
for _k, _en, _ru in (("what", "What and why", "Что и зачем"), ("impact", "Impact", "Связи"),
                     ("domains", "Domains and layers", "Домены и слои"), ("api", "API", "API"), ("data", "Data", "Данные"),
                     ("schema", "DB schema", "Схема БД"), ("tx", "Transaction boundaries", "Границы транзакций"),
                     ("concurrency", "Concurrency", "Конкурентность"), ("perf", "Performance", "Производительность"),
                     ("approval", "Needs approval", "Требует согласования"), ("rollout", "Rollout and operations", "Выкатка и эксплуатация"),
                     ("sensitive", "Sensitive areas", "Чувствительные зоны"), ("sdk", "SDK", "SDK"), ("list", "List", "Список"),
                     ("service", "New service", "Новый сервис"), ("contracts", "Contracts", "Контракты"),
                     ("layer-contracts", "Layer contracts", "Контракты слоёв"), ("questions", "Open questions", "Открытые вопросы"),
                     ("stages", "Stages", "Этапы"), ("parts", "Parts", "Части"),
                     ("boundaries", "Boundaries and modules", "Границы и модули"),
                     ("entities", "Entities and ownership", "Сущности и владение"),
                     ("constraints", "Constraints", "Ограничения"), ("adr", "ADR candidates", "Кандидаты в ADR"),
                     ("c4", "C4 diagrams", "Диаграммы C4")):
    term(f"design.section.{_k}", _en, *([_ru] if _ru != _en else []), where=_DES)
term("plan.ctx.design", "design", "дизайн", where="plan.md «context» mark `design: <Section>, …` (tools/plan/plan.py)")
term("plan.ctx.like", "like", "по образцу", where="plan.md «context» mark `like: <path>` — the task repeats the form of an existing "
     "file or folder; the card's `like_limit` applies (approaches/process/models.md, «Task size»; tools/plan/plan.py, tools/models/models.py)")
term("facts.stale", "stale", "устарел", where="tools/facts/facts.py: `stale: <reason>` in a snapshot header or a citing line (sources.md#fresh)")
term("facts.data-age", "Data age", "Давность данных", where="tools/facts/facts.py: `Data age: <N> months` in requirements.md (sources.md#fresh)")
# answers.md approval of a migration (skills/jdi, Phase 2; tools/plan/plan.py)
term("answers.db-schema", "DB schema", "Схема БД", "схема БД", where="answers.md line approving a migration: `DB schema: yes`")
term("answers.decisions", "Decisions", "Решения", where="answers.md section with the user's answers (role-chain.md, artifacts; tools/plan/plan.py: "
     "a non-empty section — Phase 2 passed)")
term("answers.yes", "yes", "approved", "agreed", "ok", "да", "согласовано", "одобрено", "ок", where="answers.md approval word on the «DB schema» line")
# other artifact templates checked by tools/guard/result.py
_BUG = "bug.md section (approaches/process/bugfix.md, «bug.md»)"
for _k, _en, _ru in (("symptom", "Symptom", "Симптом"), ("test", "Test", "Тест"), ("cause", "Cause", "Причина"),
                     ("fix", "Fix", "Исправление"), ("data", "Corrupted data", "Испорченные данные"),
                     ("out", "Out of scope", "Вне задачи")):
    term(f"bug.section.{_k}", _en, _ru, where=_BUG)
_TH = "threats.md table column (approaches/process/security.md, mode `design`)"
for _k, _en, _ru in (("where", "Where", "Где"), ("threat", "Threat", "Угроза"), ("tag", "Tag", "Тег"),
                     ("measure", "Measure", "Мера"), ("layer", "Layer", "Слой"), ("test", "Test", "Тест")):
    term(f"threats.col.{_k}", _en, _ru, where=_TH + "; matched as a prefix")
term("threats.section.decisions", "Decisions needed", "Решения", "Нужные решения", "Требуются решения",
     where="threats.md: the only `## ` heading (prefix; approaches/process/security.md, mode `design`; tools/guard/result.py)")
# `## ` headings of requirements.md and mr-<number>.md — prefix (tools/guard/result.py: a heading off the list)
_REQ = "requirements.md heading (prefix; approaches/process/analysis.md, format; tools/guard/result.py: a heading off the list)"
for _k, _en, *_ru in (("participants", "Participants", "Участники"), ("scenarios", "Scenarios", "Сценарии"),
                      ("rules", "Business rules", "Бизнес-правила", "Бизнес правила", "Правила"),
                      ("invariants", "Invariants", "Инварианты"), ("nfr", "Non-functional", "Нефункциональные"),
                      ("boundaries", "Boundaries", "Границы"), ("screens", "Screens", "Экраны"),
                      ("terms", "Terms", "Термины", "Глоссарий"),
                      ("ambiguities", "Ambiguities", "Неясности", "Неоднозначности", "Открытые вопросы")):
    term(f"req.section.{_k}", _en, *_ru, where=_REQ)
_MR = "mr-<number>.md heading (prefix; approaches/process/mr-threads.md, Step 4; tools/guard/result.py mr)"
for _k, _en, *_ru in (("comments", "Comments", "Комментарии"), ("asks", "Author asks", "Автор просит", "Просьбы автора"),
                      ("decisions", "Decisions", "Решения"), ("plan", "Fix plan", "План исправлений", "План правок"),
                      ("replies", "Thread replies", "Ответы в треды", "Ответы на треды", "Ответы"),
                      ("result", "Result", "Итог", "Результат")):
    term(f"mr.section.{_k}", _en, *_ru, where=_MR)
# rules-log.md header columns (core/rules-evolution.md, entry format; tools/guard/result.py) — prefix
_RLC = "rules-log.md header column (prefix; core/rules-evolution.md, entry format; tools/guard/result.py)"
for _k, _en, *_ru in (("type", "Type", "Тип"), ("where", "Where", "Где"), ("what", "What happened", "Что произошло", "Что случилось"),
                      ("rule", "Rule", "Правило"), ("done", "What was done", "Что сделано"),
                      ("who", "Who decided", "Кто решил"), ("proposal", "Proposal", "Предлож")):
    term(f"rlog.col.{_k}", _en, *_ru, where=_RLC)
# review / critique / factcheck reports (approaches/process/review.md «Report», «Persistence»; tools/guard/result.py)
_REP = "review.md report (approaches/process/review.md, «Persistence»)"
term("report.sec.security", "Security", "Безопасность", where=_REP + ": finding section heading (after an emoji), level [SECURITY]")
term("report.sec.errors", "Errors", "Ошибки", where=_REP + ": finding section heading, level [ERROR]")
term("report.sec.warnings", "Warnings", "Предупреждения", where=_REP + ": finding section heading, level [WARNING]")
term("report.sec.info", "Info", "Инфо", where=_REP + ": finding section heading, level [INFO]")
term("report.row.security", "Vulnerabilities", "Уязвимостей", where=_REP + ": Summary row — count of the Security section")
term("report.row.errors", "Errors", "Ошибок", where=_REP + ": Summary row — count of the Errors section")
term("report.row.warnings", "Warnings", "Предупреждений", where=_REP + ": Summary row — count of the Warnings section")
term("report.row.info", "Info", "Инфо", where=_REP + ": Summary row — count of the Info section")
term("report.col.category", "Category", "Категория", where=_REP + ": tag column of a finding table")
term("report.col.vulnerability", "Vulnerability", "Уязвимость", where=_REP + ": tag column of the Security table")
term("report.verdict", "Verdict", "Вердикт", where=_REP + "; critique.md, factcheck.md: verdict row or line")
term("report.v.passed", "PASSED", "ПРОЙДЕНО", where=_REP + ": verdict — 0 errors, 0 [SECURITY]")
term("report.v.changes", "CHANGES NEEDED", "НУЖНЫ ПРАВКИ", where=_REP + ": verdict — 1–3 errors, 0 [SECURITY]")
term("report.v.critical", "CRITICAL", "КРИТИЧНО", where=_REP + ": verdict — [SECURITY], 4+ errors or a forbidden layer dependency")
term("report.v.not_accepted", "NOT ACCEPTED", "НЕ ПРИНЯТО", where="critique.md verdict (skills/jdi-critic) — an [ERROR] row")
term("report.v.accepted", "ACCEPTED", "ПРИНЯТО", where="critique.md verdict (skills/jdi-critic) — no [ERROR]")
term("report.v.not_verified", "NOT VERIFIED", "НЕ СВЕРЕНО", where="factcheck.md verdict (skills/jdi-factcheck) — an [ERROR] row")
term("report.v.verified", "VERIFIED", "СВЕРЕНО", where="factcheck.md verdict (skills/jdi-factcheck) — no [ERROR]")
term("report.round", "Round", "Круг", where=_REP + ": repeat round section heading «Round N» (also critique.md)")
term("report.state-ref", "State ref", "Ref состояния", where=_REP + ": line `State ref: <sha>` of round 2+ — the reviewed state "
     "before the fix from the brief (review.md, «Repeat round»; result.py checks it resolves to a commit)")
term("answers.review-round", "Review round", "Круг ревью", where="answers.md line approving a round past 3 of a "
     "report (review, critique, factcheck): `Review round 4: yes` (review.md, «Repeat round»; tools/guard/result.py)")
term("report.col.confirmation", "Confirmation", "Подтверждение", where=_REP + ": [SECURITY] table column (security-audit.md#confirm-by-test)")
term("report.conf.reading", "by reading", "по чтению", where=_REP + ": «Confirmation» status — the trace is in the description")
term("report.conf.test", "confirmed by a test", "подтверждено тестом", where=_REP + ": «Confirmation» status, then `<test file>::<test name>`")
term("report.conf.not", "not confirmed", "не подтверждено", where=_REP + ": «Confirmation» status, then `— <reason>`")
term("report.conf.stand", "confirmed by a run on the stand", "подтверждено запуском на стенде",
     where=_REP + ": «Confirmation» status, then the command and its date (core/principles.md#env-runs)")
term("report.conf.rechecked", "by reading — rechecked by a second agent", "по чтению — перепроверено вторым агентом",
     where=_REP + ": «Confirmation» status — the code path to the consequence traced again by another agent (security-audit.md#confirm-by-test)")
term("report.conf.source", "by a source", "по источнику",
     where=_REP + ": «Confirmation» status, then `S<n>` and the date (modules/pdf/render.md, `report.base`; tools/guard/claims.py `confirmation`)")
term("report.conf.calc", "by a calculation", "по расчёту",
     where=_REP + ": «Confirmation» status, then the script or the sum (modules/pdf/render.md, `report.base`; tools/guard/claims.py `confirmation`)")
_HOW = "report.base (modules/pdf/render.md): block in the card of a report kind; tools/guard/claims.py `how_problems`"
term("report.how", "How obtained", "Как получено", where=_HOW + " — the block heading")
term("report.how.sources", "Sources", "Источники", where=_HOW + " — line: what was read or asked, with the date of the data")
term("report.how.tools", "Tools", "Инструменты", where=_HOW + " — line: scripts, scanners, tests")
term("report.how.coverage", "Coverage", "Покрытие", where=_HOW + " — line: the share checked, «N of M», or «not measured — <reason>»")
term("report.how.none", "not measured", "не измерено", where=_HOW + " — the value of «Coverage» with no data, then `— <reason>`")
_COND = "report.base (modules/pdf/render.md): conditional conclusion table in the section «Unverified and inexact»; tools/guard/claims.py `is_conditional`"
term("report.cond.conclusion", "Conclusion", "Вывод", where=_COND + " — column: what follows if the fact is confirmed")
term("report.cond.if", "If", "Если", where=_COND + " — column: the unverified fact, with its mark")
term("report.cond.otherwise", "Otherwise", "Иначе", where=_COND + " — column: what follows if it is not")
term("report.cond.ask", "Question to", "Кому вопрос", where=_COND + " — column: who confirms and what exactly")
term("bug.prefix.not-run", "did not run", "не запускалось", "не запустилось", where="bug.md «Test»: the pre-fix copy check did not run "
     "(approaches/process/bugfix.md, item 2; tools/guard/result.py)")
term("bug.prefix.line", "Check on the pre-fix copy", "Проверка на копии до исправления", where="bug.md «Test»: the line of the pre-fix "
     "copy check — fails / passes / did not run (why) (approaches/process/bugfix.md, «bug.md»; tools/guard/result.py)")
term("bug.prefix.fails", "fails", "failed", "падает", "упал", "упало", where="bug.md «Check on the pre-fix copy» value: the bug test fails on the "
     "pre-fix copy (tools/guard/result.py)")
term("bug.prefix.passes", "passes", "проходит", "прошёл", "прошел", where="bug.md «Check on the pre-fix copy» value: the bug test passes on the "
     "pre-fix copy — it did not catch the bug (tools/guard/result.py)")
term("report.inherited", "inherited", "унаследован", where=_REP + ": an inherited finding — [WARNING] whatever the catalog level")


def glossary() -> str:
    """Markdown table of all terms for translators."""
    rows = ["| ru | en | where |", "|---|---|---|"]
    for t in TERMS.values():
        rows.append(f"| {' / '.join(t.ru)} | {t.en} | {t.where} |".replace("|  |", "| |"))
    return "\n".join(rows)


if __name__ == "__main__":
    if sys.argv[1:] == ["--glossary"]:
        print(glossary())
    else:
        print(__doc__.strip())
