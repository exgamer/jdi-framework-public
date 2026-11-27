"""PHP rule templates for phpstan (phpat + phpstan-disallowed-calls): the architecture rules class and neon — module `php`.

Shared PHP — core layers and domains, transaction side effects, repository parameters, workflow boundaries, empty catch,
debug output, structure metrics. Profile — `profile`: None — these rules only (plain PHP); a profile key (`lint.engine` slot of a module
over `php`: framework, SDK; `tools/lint/lint.py` picks it by the project's modules) — plus each profile of its
chain, general to specific: phpat class parts (`arch(rr)`), the domain module layout (`FLAT_MODULES`), own phpstan rules
(`OWN_RULES`, `neon_rules(ns)`), neon parameter entries (`NEON`, `NEON_NOTES`), phpstan extensions (`INCLUDES`), checks
after phpstan (`check`). The examples of the modules over `php` are the output of these functions with their profile;
comparison — `maintain/tools/check/lint-rules.py`.
"""
from __future__ import annotations
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "lint"))
import lint  # noqa: E402  — module profiles

LAYERS = ("Core", "Domains", "Entrypoints", "Infrastructure", "Workflows")


def snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def regex_root(root: str) -> str:
    """App\\Billing → App\\\\\\\\Billing for a single-quoted PHP string with a regex."""
    return root.replace("\\", "\\\\\\\\")


# The project's shared module inside Domains (old layout) — not a domain: every domain knows it, it knows no domains
SHARED = ("Common", "Shared")


def chain(profile) -> list:
    """Profile modules of the chain, general to specific (framework, then SDK) — their `lint.engine` slot files; None — none."""
    return [lint.load(key) for _, key, _ in lint.links(profile)[1:]] if profile else []


def domain_modules(dom_dir: Path, src_domains=frozenset(), profile=None) -> dict[str, list[str]]:
    """Modules of each domain — namespace relative to the domain: `Modules\\{Module}` (dirs `Domains/{Domain}/Modules/*`, SDK
    module layout) or — when every profile of the chain allows it (`FLAT_MODULES`, default — yes) and for a domain without
    `Modules/` and `src/` — `{Module}` (dirs `Domains/{Domain}/*`, flat layout); `Common` in the list — the domain has
    `Domains/{Domain}/Common/`, `Modules\\Common` — dir `Modules/Common` (shared code of modules, not a module; rules — as for
    `Common/`). Domains from `src_domains` — layout `Domains/{Domain}/src/Modules/*` (and `src/Common/`): the project psr-4 maps
    `Domains/{Domain}/src` to `…\\Domains\\{Domain}`, so the module namespace is the same as for `Domains/{Domain}/Modules/*`;
    `src/` without such psr-4 — no module rules."""
    out = {}
    for d in sorted(p for p in dom_dir.iterdir() if p.is_dir()) if dom_dir.is_dir() else []:
        bases = [d] + ([d / "src"] if d.name in src_domains else [])
        flat = all(getattr(p, "FLAT_MODULES", True) for p in chain(profile)) and not (d / "Modules").is_dir() and not (d / "src").is_dir()
        if flat:
            names = sorted(p.name for p in d.iterdir() if p.is_dir() and p.name != "Common")
        else:
            names = sorted({"Modules\\" + p.name
                            for b in bases if (b / "Modules").is_dir() for p in (b / "Modules").iterdir() if p.is_dir()})
        out[d.name] = names + (["Common"] if any((b / "Common").is_dir() for b in bases) else [])
    return out


# phpat class parts without a profile; each profile of the chain replaces parts with its own (`arch(rr)` of the profile)
BASE_ARCH = {
    "selector_interface": "",
    "models": "",
    "infrastructure": "Selector::inNamespace(self::ROOT . '\\Infrastructure')",
    "entry_why": "an entry point goes via a service or workflow, DI wires the infrastructure",
    "helper": "",
    "domain_why": "the domain does not know infrastructure, entry points and workflows",
}


def render_arch(namespace: str, root: str, domains: list[str], modules: dict[str, list[str]] | None = None, profile=None) -> str:
    """phpat rules class. Profiles of the chain change class parts (`arch(rr)` of the profile: e.g. an SDK profile allows an
    ORM model for the domain and entry point); without them — Infrastructure is closed to them entirely."""
    modules = modules or {}
    rr = regex_root(root)
    parts = dict(BASE_ARCH)
    for p in chain(profile):
        parts.update(p.arch(rr) if hasattr(p, "arch") else {})
    selector_interface, models, infrastructure = parts["selector_interface"], parts["models"], parts["infrastructure"]
    entry_why, helper, domain_why = parts["entry_why"], parts["helper"], parts["domain_why"]
    # Domains/Common, Domains/Shared — the project's shared module inside Domains (old layout), not a domain: every domain
    # knows it, and it knows neither domains nor outer layers
    shared = [d for d in domains if d in SHARED]
    domains = [d for d in domains if d not in SHARED]
    out = [f"""<?php

declare(strict_types=1);

namespace {namespace};

use PHPat\\Selector\\Selector;
{selector_interface}use PHPat\\Test\\Builder\\Rule;
use PHPat\\Test\\PHPat;

/**
 * Layer and domain boundaries of the subproject — checked by phpstan (phpat); built by the framework's PHP rules generator (lint.py php), edit the generator.
 *
 * @author Name Surname <name@example.com>
 */
final class LayersArchitecture
{{
    private const ROOT = '{root}';
{models}
    public function test_domain_does_not_know_outer_layers(): Rule
    {{
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\\Domains'))
            ->shouldNotDependOn()
            ->classes(
                {infrastructure},
                Selector::inNamespace(self::ROOT . '\\Entrypoints'),
                Selector::inNamespace(self::ROOT . '\\Workflows'),
            )
            ->because('{domain_why} — port in the domain, adapter in Infrastructure');
    }}
"""]
    for d in domains:
        others = [o for o in domains if o != d]
        if not others:
            continue
        targets = "\n".join(f"                Selector::inNamespace(self::ROOT . '\\Domains\\{o}')," for o in others)
        out.append(f"""
    public function test_{snake(d)}_does_not_know_other_domains(): Rule
    {{
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\\Domains\\{d}'))
            ->shouldNotDependOn()
            ->classes(
{targets}
            )
            ->because('another domain — via a workflow or Common');
    }}
""")
    # A domain module does not know a sibling module of the same domain (a rule per module of a domain with two or more
    # modules); the domain's Common — shared code of its modules — knows none of them
    for d in domains:
        commons = [m for m in modules.get(d, []) if m.rsplit("\\", 1)[-1] == "Common"]
        mods = [m for m in modules.get(d, []) if m not in commons]
        for m in mods + commons:
            common = m in commons
            others = mods if common else [o for o in mods if o != m]
            if not others:
                continue
            src = f"Domains\\{d}\\{m}"
            if common:  # Common/ and Modules/Common together — the second gets its own name
                name = f"test_{snake(d)}_{'modules_' if m != 'Common' and len(commons) > 1 else ''}common_does_not_know_modules"
            else:
                name = f"test_{snake(d)}_{snake(m.rsplit(chr(92), 1)[-1])}_does_not_know_other_modules"
            why = (f"Common of domain {d} is shared code of its modules: modules know it, it does not know them" if common
                   else f"sibling module of domain {d} — interface at the consumer, DI wires it to the sibling; shared code of modules — Domains/{d}/Common")
            targets = "\n".join(f"                Selector::inNamespace(self::ROOT . '\\Domains\\{d}\\{o}')," for o in others)
            out.append(f"""
    public function {name}(): Rule
    {{
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\\{src}'))
            ->shouldNotDependOn()
            ->classes(
{targets}
            )
            ->because('{why}');
    }}
""")
    for s in shared if domains else []:
        targets = "\n".join(f"                Selector::inNamespace(self::ROOT . '\\Domains\\{o}')," for o in domains)
        out.append(f"""
    public function test_domains_{snake(s)}_has_no_domain_dependencies(): Rule
    {{
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\\Domains\\{s}'))
            ->shouldNotDependOn()
            ->classes(
{targets}
            )
            ->because('Domains/{s} is the project shared module: domains know it, it does not know domains — same rule as Common/ (common-with-logic)');
    }}
""")
    layers = "\n".join(f"                Selector::inNamespace(self::ROOT . '\\{l}')," for l in LAYERS)
    out.append(f"""
    public function test_common_has_no_layer_dependencies(): Rule
    {{
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\\Common'))
            ->shouldNotDependOn()
            ->classes(
{layers}
            )
            ->because('Common is a shared vocabulary without layer dependencies');
    }}

    public function test_workflow_does_not_call_workflow(): Rule
    {{
        return PHPat::rule()
            ->classes(Selector::classname('/^{rr}\\\\\\\\Workflows\\\\\\\\.+Workflow$/', true))
            ->shouldNotDependOn()
            ->classes(Selector::classname('/^{rr}\\\\\\\\Workflows\\\\\\\\.+Workflow$/', true))
            ->because('a workflow does not call another workflow — shared logic goes to domains');
    }}

    public function test_entrypoint_does_not_know_infrastructure(): Rule
    {{
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\\Entrypoints'))
            ->shouldNotDependOn()
            ->classes({infrastructure})
            ->because('{entry_why}');
    }}
{helper}}}
""")
    return "".join(out)



def render_layers_neon(arch_class: str) -> str:
    """phpstan rules config of the layer check alone (`lint.py php --layers`): the phpat class of `render_arch`."""
    return f"""# Layer rules only: built by the framework's PHP rules generator (lint.py php --layers), edit the generator.
services:
    -
        class: {arch_class}
        tags:
            - phpat.test
"""


TX_RULE = "TransactionSideEffectRule"

_TX_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr\ArrowFunction;
use PhpParser\Node\Expr\Closure;
use PhpParser\Node\Expr\FuncCall;
use PhpParser\Node\Expr\MethodCall;
use PhpParser\Node\Expr\PropertyFetch;
use PhpParser\Node\Expr\StaticCall;
use PhpParser\Node\Identifier;
use PhpParser\Node\Name;
use PhpParser\NodeFinder;
use PHPStan\Analyser\Scope;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag long-transaction: in the callback of *TransactionManager*::run() — no side effects that do not roll back: dispatch()/
 * event()/broadcast(), facades Http/Mail/Notification/Queue/Storage/Cache/Event/Bus, a ::dispatch() of a job, a call on a
 * $this-> dependency of type (or, type unknown, property name) *Notifier/*Publisher/*Sender/*Client/*Mailer/*Gateway/
 * *QueueManager/*RabbitManager/*FileManager/*Cache*. Tests are not checked.
 *
 * @implements Rule<MethodCall>
 */
final class TransactionSideEffectRule implements Rule
{
    private const FUNCTIONS = ['dispatch', 'dispatch_sync', 'event', 'broadcast'];

    private const FACADES = ['Http', 'Mail', 'Notification', 'Queue', 'Storage', 'Cache', 'Event', 'Bus'];

    private const PORT = '/(Notifier|Publisher|Sender|Client|Mailer|Gateway|QueueManager|RabbitManager|FileManager|Cache\w*)(Interface)?$/';

    public function getNodeType(): string
    {
        return MethodCall::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        if (!$node->name instanceof Identifier || $node->name->toString() !== 'run' || str_contains(str_replace('\\', '/', $scope->getFile()), '/tests/')) {
            return [];
        }
        $manager = array_filter($scope->getType($node->var)->getObjectClassNames(), static fn (string $c): bool => str_contains($c, 'TransactionManager'));
        $callback = $node->getArgs()[0]->value ?? null;
        if ($manager === [] || (!$callback instanceof Closure && !$callback instanceof ArrowFunction)) {
            return [];
        }
        $errors = [];
        foreach ((new NodeFinder())->find($callback instanceof Closure ? $callback->stmts : [$callback->expr], static fn (Node $n): bool => $n instanceof FuncCall || $n instanceof StaticCall || $n instanceof MethodCall) as $call) {
            $what = null;
            if ($call instanceof FuncCall && $call->name instanceof Name && in_array(strtolower($call->name->toString()), self::FUNCTIONS, true)) {
                $what = $call->name->toString() . '()';
            } elseif ($call instanceof StaticCall && $call->class instanceof Name && $call->name instanceof Identifier) {
                $class = $call->class->toString();
                $short = substr($class, (int) strrpos('\\' . $class, '\\'));
                if (in_array($short, self::FACADES, true) || str_starts_with(strtolower($call->name->toString()), 'dispatch')) {
                    $what = $short . '::' . $call->name->toString() . '()';
                }
            } elseif ($call instanceof MethodCall && $call->var instanceof PropertyFetch && $call->var->var instanceof Node\Expr\Variable
                && $call->var->var->name === 'this' && $call->var->name instanceof Identifier && $call->name instanceof Identifier) {
                $types = $scope->getType($call->var)->getObjectClassNames();
                $port = $types === []
                    ? preg_match('/(notifier|publisher|sender|client|mailer|gateway|cache)$/i', $call->var->name->toString()) === 1
                    : array_filter($types, static fn (string $c): bool => preg_match(self::PORT, $c) === 1) !== [];
                if ($port) {
                    $what = '$this->' . $call->var->name->toString() . '->' . $call->name->toString() . '()';
                }
            }
            if ($what !== null) {
                $errors[] = RuleErrorBuilder::message(sprintf('%s inside a transaction — a side effect that does not roll back; after commit (long-transaction)', $what))
                    ->identifier('devFramework.longTransaction')->line($call->getStartLine())->build();
            }
        }

        return $errors;
    }
}
"""


PARAM_RULE = "RepositoryParamUnusedRule"

_PARAM_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr\FuncCall;
use PhpParser\Node\Expr\Variable;
use PhpParser\Node\Name;
use PhpParser\NodeFinder;
use PHPStan\Analyser\Scope;
use PHPStan\Node\InClassNode;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag repository-param-unused: a parameter of a public method of a *Repository class in Infrastructure/ is used in the
 * method body (unsetDefault(int $id) without $id is an UPDATE of every row). Not checked: the constructor, abstract
 * methods, an empty body (no-op implementation), a body with compact()/func_get_args()/get_defined_vars(), tests. Any
 * occurrence of the variable counts as use (also a reassignment, unset()/isset(), a shadowing closure, arrow function or foreach variable).
 *
 * @implements Rule<InClassNode>
 */
final class RepositoryParamUnusedRule implements Rule
{
    public function getNodeType(): string
    {
        return InClassNode::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        $file = str_replace('\\', '/', $scope->getFile());
        $name = $node->getClassReflection()->getName();
        if (str_contains($file, '/tests/') || !str_contains($file, '/Infrastructure/') || !str_ends_with($name, 'Repository')) {
            return [];
        }
        $finder = new NodeFinder();
        $errors = [];
        foreach ($node->getOriginalNode()->getMethods() as $method) {
            if (!$method->isPublic() || $method->stmts === null || $method->stmts === [] || strtolower($method->name->toString()) === '__construct') {
                continue;
            }
            $dynamic = $finder->findFirst($method->stmts, static fn (Node $n): bool => $n instanceof FuncCall && $n->name instanceof Name
                && in_array(strtolower($n->name->toString()), ['compact', 'func_get_args', 'get_defined_vars'], true));
            if ($dynamic !== null) {
                continue;
            }
            $used = [];
            foreach ($finder->findInstanceOf($method->stmts, Variable::class) as $variable) {
                if (is_string($variable->name)) {
                    $used[$variable->name] = true;
                }
            }
            foreach ($method->params as $param) {
                if ($param->var instanceof Variable && is_string($param->var->name) && !isset($used[$param->var->name])) {
                    $errors[] = RuleErrorBuilder::message(sprintf(
                        '%s::%s(): parameter $%s does not take part in the query — a missing condition writes or reads every row (repository-param-unused)',
                        $node->getClassReflection()->getName(),
                        $method->name->toString(),
                        $param->var->name,
                    ))
                        ->identifier('devFramework.repositoryParamUnused')->line($param->getStartLine())->build();
                }
            }
        }

        return $errors;
    }
}
"""


WORKFLOW_RULE = "WorkflowCallsWorkflowRule"

_WORKFLOW_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Name\FullyQualified;
use PhpParser\NodeFinder;
use PHPStan\Analyser\Scope;
use PHPStan\Node\InClassNode;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag workflow-calls-workflow: a helper class of Workflows\** (not *Workflow: Support\, DTO\, an assembler, a job…) references
 * a *Workflow class of another workflow folder. A workflow folder — the namespace of a *Workflow class with its
 * subnamespaces: a helper belongs to the workflows of the folders it lies in, so a *Workflow of its own namespace or an
 * enclosing one is allowed, any other — a finding. A *Workflow class itself — phpat test_workflow_does_not_call_workflow.
 * References — names in code (type, new, static call, ::class, instanceof, catch, trait); PHPDoc only — not seen. Tests not checked.
 *
 * @implements Rule<InClassNode>
 */
final class WorkflowCallsWorkflowRule implements Rule
{
    private const LAYER = '\\Workflows\\';

    public function getNodeType(): string
    {
        return InClassNode::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        $file = str_replace('\\', '/', $scope->getFile());
        $name = $node->getClassReflection()->getName();
        $at = strpos($name, self::LAYER);
        if ($at === false || str_contains($file, '/tests/') || str_ends_with($name, 'Workflow')) {
            return [];
        }
        $root = substr($name, 0, $at + strlen(self::LAYER));
        $own = substr($name, 0, (int) strrpos($name, '\\'));
        $errors = [];
        $seen = [];
        foreach ((new NodeFinder())->findInstanceOf([$node->getOriginalNode()], FullyQualified::class) as $ref) {
            $target = $ref->toString();
            if (isset($seen[$target]) || !str_ends_with($target, 'Workflow') || !str_starts_with($target, $root)) {
                continue;
            }
            $seen[$target] = true;
            $folder = substr($target, 0, (int) strrpos($target, '\\'));
            if ($own === $folder || str_starts_with($own, $folder . '\\')) {
                continue;
            }
            $errors[] = RuleErrorBuilder::message(sprintf(
                '%s is a helper of workflow folder %s and depends on %s of another workflow — a workflow does not call a workflow, shared logic goes to domains (workflow-calls-workflow)',
                $name,
                $own,
                $target,
            ))
                ->identifier('devFramework.workflowCallsWorkflow')->line($ref->getStartLine())->build();
        }

        return $errors;
    }
}
"""


CATCH_RULE = "EmptyCatchRule"

_CATCH_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Name;
use PhpParser\Node\Stmt\Catch_;
use PhpParser\Node\Stmt\Nop;
use PHPStan\Analyser\Scope;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag error-swallowed-silently: a catch block without statements (a comment is not a statement) — the error is lost.
 * Tests are not checked.
 *
 * @implements Rule<Catch_>
 */
final class EmptyCatchRule implements Rule
{
    public function getNodeType(): string
    {
        return Catch_::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        if (str_contains(str_replace('\\', '/', $scope->getFile()), '/tests/')) {
            return [];
        }
        foreach ($node->stmts as $stmt) {
            if (!$stmt instanceof Nop) {
                return [];
            }
        }
        $types = implode('|', array_map(static fn (Name $type): string => $type->toString(), $node->types));

        return [
            RuleErrorBuilder::message(sprintf('empty catch (%s) — the error is lost: rethrow it with context or report it (error-swallowed-silently)', $types))
                ->identifier('devFramework.errorSwallowedSilently')
                ->build(),
        ];
    }
}
"""


def render_param_rule(namespace: str) -> str:
    """Own phpstan rule: a public repository method parameter unused in the body (`modules/backend/architecture/layers.md`, «Layer rules»)."""
    return _PARAM_RULE_PHP.replace("__NS__", namespace)


def render_tx_rule(namespace: str) -> str:
    """Own phpstan rule: a side effect in a transaction callback (`modules/backend/patterns/transactions.md`)."""
    return _TX_RULE_PHP.replace("__NS__", namespace)


def render_catch_rule(namespace: str) -> str:
    """Own phpstan rule: an empty catch block (`modules/php/checklist.md#empty-catch`)."""
    return _CATCH_RULE_PHP.replace("__NS__", namespace)


def render_workflow_rule(namespace: str) -> str:
    """Own phpstan rule: a helper of a workflow folder references a *Workflow of another folder (`modules/backend/checklist.md#domain-boundary`)."""
    return _WORKFLOW_RULE_PHP.replace("__NS__", namespace)


# Structure metrics — candidates for the reviewer, not findings: only in the `lint.py php` run (`render_neon(…,
# metrics=True)`), not in the example's phpstan-rules.neon (a project's own phpstan fails on any error). Identifier
# `devFramework.candidate.<metric>` — `phpstan_report` prints «candidate — verify» and does not count it. Thresholds —
# defaults of the reviewer analyzer; a metric over its threshold (`workflow-domains` — at or under it: a candidate) — RULES.md row `metric:<key>`.
METRICS = {"complexity": 10, "depth": 3, "method-lines": 40, "params": 4, "public-methods": 10, "dependencies": 7,
           "chain": 3, "returns": 4, "types-per-file": 1, "workflow-domains": 1}
METRICS_RULE = "StructureMetricsRule"
CHAIN_RULE = "CallChainRule"

_METRICS_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr;
use PhpParser\Node\Stmt;
use PhpParser\NodeFinder;
use PHPStan\Analyser\Scope;
use PHPStan\Node\FileNode;
use PHPStan\Rules\IdentifierRuleError;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Structure metrics — candidates for the reviewer (identifier devFramework.candidate.*: lint.py prints «candidate — verify»,
 * the run does not fail): cyclomatic complexity, block depth, method length (not in *Repository), parameters (not
 * __construct), return count, public methods (not *Dto: getters and setters) and constructor dependencies of a class, named
 * types per file (core/style.md, «Code form»). Tests and database/ are not checked.
 *
 * @implements Rule<FileNode>
 */
final class StructureMetricsRule implements Rule
{
    private const MAX = __MAX__;

    private const BLOCKS = [Stmt\If_::class, Stmt\For_::class, Stmt\Foreach_::class, Stmt\While_::class, Stmt\Do_::class,
        Stmt\Switch_::class, Stmt\TryCatch::class, Expr\Closure::class];

    private const BRANCHES = [Stmt\If_::class, Stmt\ElseIf_::class, Stmt\For_::class, Stmt\Foreach_::class, Stmt\While_::class,
        Stmt\Do_::class, Stmt\Catch_::class, Expr\Ternary::class, Expr\BinaryOp\BooleanAnd::class, Expr\BinaryOp\BooleanOr::class,
        Expr\BinaryOp\LogicalAnd::class, Expr\BinaryOp\LogicalOr::class];

    public function getNodeType(): string
    {
        return FileNode::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        $file = str_replace('\\', '/', $scope->getFile());
        if (str_contains($file, '/tests/') || str_contains($file, '/database/')) {
            return [];
        }
        $errors = [];
        $types = array_values(array_filter((new NodeFinder())->findInstanceOf($node->getNodes(), Stmt\ClassLike::class),
            static fn (Stmt\ClassLike $c): bool => $c->name !== null));
        if (count($types) > self::MAX['types-per-file']) {
            $names = implode(', ', array_map(static fn (Stmt\ClassLike $c): string => (string) $c->name, $types));
            $errors[] = self::error($types[1]->getStartLine(), 'types-per-file', sprintf('file declares %d types (%s) — one class, interface, enum or trait per file (several-types-in-file)', count($types), $names));
        }
        foreach ($types as $type) {
            array_push($errors, ...self::classMetrics($type));
        }

        return $errors;
    }

    /** @return list<IdentifierRuleError> */
    private static function classMetrics(Stmt\ClassLike $class): array
    {
        $errors = [];
        $name = (string) $class->name;
        $public = array_filter($class->getMethods(), static fn (Stmt\ClassMethod $m): bool => $m->isPublic() && !str_starts_with($m->name->toString(), '__'));
        if ($class instanceof Stmt\Class_ && count($public) > self::MAX['public-methods'] && preg_match('/(Dto|DTO)$/', $name) !== 1) {
            $errors[] = self::error($class->getStartLine(), 'public-methods', sprintf('class %s has %d public methods (max %d) — check whether responsibilities got mixed (class-too-wide)', $name, count($public), self::MAX['public-methods']));
        }
        $constructor = $class->getMethod('__construct');
        $deps = $constructor === null ? 0 : count(array_filter($constructor->params, static fn (Node\Param $p): bool => $p->type instanceof Node\Name
            || ($p->type instanceof Node\NullableType && $p->type->type instanceof Node\Name)));
        if ($class instanceof Stmt\Class_ && $deps > self::MAX['dependencies']) {
            $errors[] = self::error($class->getStartLine(), 'dependencies', sprintf('class %s has %d constructor dependencies (max %d) — check whether responsibilities got mixed (class-too-wide)', $name, $deps, self::MAX['dependencies']));
        }
        foreach ($class->getMethods() as $method) {
            if ($method->stmts === null) {
                continue;
            }
            $what = $name . '::' . $method->name->toString() . '()';
            $line = $method->getStartLine();
            $stmts = $method->stmts;
            $complexity = 1 + self::count($stmts, true, static fn (Node $n): bool => in_array($n::class, self::BRANCHES, true)
                || ($n instanceof Stmt\Case_ && $n->cond !== null) || ($n instanceof Node\MatchArm && $n->conds !== null));
            if ($complexity > self::MAX['complexity']) {
                $errors[] = self::error($line, 'complexity', sprintf('%s has cyclomatic complexity %d (max %d) — split into steps or early exits; a flat switch/match over values is fine (complexity-too-high)', $what, $complexity, self::MAX['complexity']));
            }
            $depth = self::depth($stmts);
            if ($depth > self::MAX['depth']) {
                $errors[] = self::error($line, 'depth', sprintf('%s nests blocks %d deep (max %d) — early exit, continue or a method (nested-call-chain)', $what, $depth, self::MAX['depth']));
            }
            $lines = $stmts === [] ? 0 : end($stmts)->getEndLine() - $stmts[0]->getStartLine() + 1;
            if ($lines > self::MAX['method-lines'] && !str_ends_with($name, 'Repository')) {
                $errors[] = self::error($line, 'method-lines', sprintf('%s is %d lines (max %d) — extract steps into private methods (function-too-long)', $what, $lines, self::MAX['method-lines']));
            }
            if ($method->name->toString() !== '__construct' && count($method->params) > self::MAX['params']) {
                $errors[] = self::error($line, 'params', sprintf('%s has %d parameters (max %d) — a parameters DTO (too-many-params)', $what, count($method->params), self::MAX['params']));
            }
            $returns = self::count($stmts, false, static fn (Node $n): bool => $n instanceof Stmt\Return_);
            if ($returns > self::MAX['returns']) {
                $errors[] = self::error($line, 'returns', sprintf('%s has %d return statements (max %d) — early exits at the top, one result at the end (too-many-returns)', $what, $returns, self::MAX['returns']));
            }
        }

        return $errors;
    }

    private static function error(int $line, string $metric, string $message): IdentifierRuleError
    {
        return RuleErrorBuilder::message($message)->identifier('devFramework.candidate.' . lcfirst(str_replace('-', '', ucwords($metric, '-'))))->line($line)->build();
    }

    /**
     * Nodes matching $match, a nested class not entered; closures — only with $closures.
     *
     * @param array<mixed> $nodes
     * @param callable(Node): bool $match
     */
    private static function count(array $nodes, bool $closures, callable $match): int
    {
        $n = 0;
        foreach ($nodes as $node) {
            if (!$node instanceof Node || $node instanceof Stmt\ClassLike || $node instanceof Expr\New_ && $node->class instanceof Stmt\Class_) {
                continue;
            }
            if (!$closures && ($node instanceof Expr\Closure || $node instanceof Expr\ArrowFunction)) {
                continue;
            }
            $n += $match($node) ? 1 : 0;
            foreach ($node->getSubNodeNames() as $sub) {
                $n += self::count(is_array($node->$sub) ? $node->$sub : [$node->$sub], $closures, $match);
            }
        }

        return $n;
    }

    /**
     * Block depth: if/loop/switch/try/closure — a level; elseif, else, case, catch — inside their block.
     *
     * @param array<mixed> $nodes
     */
    private static function depth(array $nodes): int
    {
        $max = 0;
        foreach ($nodes as $node) {
            if (!$node instanceof Node || $node instanceof Stmt\ClassLike) {
                continue;
            }
            $inner = 0;
            foreach ($node->getSubNodeNames() as $sub) {
                $inner = max($inner, self::depth(is_array($node->$sub) ? $node->$sub : [$node->$sub]));
            }
            $max = max($max, $inner + (in_array($node::class, self::BLOCKS, true) ? 1 : 0));
        }

        return $max;
    }
}
"""

_CHAIN_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr;
use PhpParser\Node\Stmt;
use PHPStan\Analyser\Scope;
use PHPStan\Rules\IdentifierRuleError;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Call chain (Law of Demeter) — a candidate for the reviewer (identifier devFramework.candidate.chain): a chain of ->/?->
 * calls and properties in a statement reaching through more than __MAX__ different objects; consecutive links on an object
 * of the same type (fluent builder, collection) or of an unknown type (magic __call) — one object. Tests and database/ are
 * not checked.
 *
 * @implements Rule<Stmt>
 */
final class CallChainRule implements Rule
{
    private const MAX = __MAX__;

    public function getNodeType(): string
    {
        return Stmt::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        $file = str_replace('\\', '/', $scope->getFile());
        if ((!$node instanceof Stmt\Expression && !$node instanceof Stmt\Return_) || $node->expr === null
            || str_contains($file, '/tests/') || str_contains($file, '/database/')) {
            return [];
        }
        $errors = [];
        self::visit($node->expr, $scope, $errors);

        return $errors;
    }

    /** @param list<IdentifierRuleError> $errors */
    private static function visit(Node $node, Scope $scope, array &$errors): void
    {
        if ($node instanceof Expr\Closure || $node instanceof Expr\ArrowFunction || $node instanceof Stmt\ClassLike) {
            return;  // their statements are checked on their own
        }
        if (!self::link($node)) {
            foreach ($node->getSubNodeNames() as $sub) {
                foreach (is_array($node->$sub) ? $node->$sub : [$node->$sub] as $child) {
                    if ($child instanceof Node) {
                        self::visit($child, $scope, $errors);
                    }
                }
            }

            return;
        }
        $links = [];
        for ($cur = $node; self::link($cur); $cur = $cur->var) {
            $links[] = $cur;
        }
        $objects = 0;
        $previous = null;
        foreach (array_reverse($links) as $link) {
            $names = $scope->getType($link->var)->getObjectClassNames();
            sort($names);
            $key = $names === [] ? null : implode('|', $names);
            // the first link — one object; a link of unknown type stays with the previous object, a new known type — +1
            $objects += $objects === 0 || ($key !== null && $key !== $previous) ? 1 : 0;
            $previous = $key ?? $previous;
        }
        if ($objects > self::MAX) {
            $errors[] = RuleErrorBuilder::message(sprintf('call chain reaches through %d objects (max %d) — a local variable or a method closer to the data (call-chain-too-long)', $objects, self::MAX))
                ->identifier('devFramework.candidate.chain')->line($node->getStartLine())->build();
        }
        foreach ($links as $link) {
            foreach ($link instanceof Expr\MethodCall || $link instanceof Expr\NullsafeMethodCall ? $link->args : [] as $arg) {
                if ($arg instanceof Node\Arg && $arg->value instanceof Node) {
                    self::visit($arg->value, $scope, $errors);
                }
            }
        }
        self::visit($cur, $scope, $errors);
    }

    /** @phpstan-assert-if-true Expr\MethodCall|Expr\NullsafeMethodCall|Expr\PropertyFetch|Expr\NullsafePropertyFetch $node */
    private static function link(Node $node): bool
    {
        return $node instanceof Expr\MethodCall || $node instanceof Expr\NullsafeMethodCall
            || $node instanceof Expr\PropertyFetch || $node instanceof Expr\NullsafePropertyFetch;
    }
}
"""


# workflow-single-domain (backend architecture/layers.md, «Service, Command/Query, Workflow») — a candidate like the metrics:
# a collector gathers the class names each Workflows\** class references, the rule walks a *Workflow class with its helpers
WORKFLOW_DEPS_COLLECTOR = "WorkflowDepsCollector"
WORKFLOW_DOMAINS_RULE = "WorkflowSingleDomainRule"

_WORKFLOW_DEPS_COLLECTOR_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Name\FullyQualified;
use PhpParser\NodeFinder;
use PHPStan\Analyser\Scope;
use PHPStan\Collectors\Collector;
use PHPStan\Node\InClassNode;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * For WorkflowSingleDomainRule: a class of Workflows\** (not tests) — its name, line and the class names its code references.
 *
 * @implements Collector<InClassNode, array{string, int, list<string>}>
 */
final class WorkflowDepsCollector implements Collector
{
    public function getNodeType(): string
    {
        return InClassNode::class;
    }

    public function processNode(Node $node, Scope $scope): ?array
    {
        $name = $node->getClassReflection()->getName();
        if (!str_contains($name, '\\Workflows\\') || str_contains(str_replace('\\', '/', $scope->getFile()), '/tests/')) {
            return null;
        }
        $refs = array_map(static fn (FullyQualified $n): string => $n->toString(),
            (new NodeFinder())->findInstanceOf([$node->getOriginalNode()], FullyQualified::class));

        return [$name, $node->getOriginalNode()->getStartLine(), array_values(array_unique($refs))];
    }
}
"""

_WORKFLOW_DOMAINS_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PHPStan\Analyser\Scope;
use PHPStan\Node\CollectedDataNode;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag workflow-single-domain — a candidate for the reviewer (identifier devFramework.candidate.workflowSingleDomain): a
 * *Workflow class that, with its helpers, references at most __MAX__ domain. Domain — {root}\Domains\{X} (its modules are the
 * same domain; Domains\Common, Domains\Shared, Core, Common, Components — not a domain); helpers — classes of the
 * workflow's namespace and its subnamespaces (not *Workflow), walked transitively. A helper not analyzed in this run
 * (lint.py --base: unchanged file) — the walk is incomplete, no candidate.
 *
 * @implements Rule<CollectedDataNode>
 */
final class WorkflowSingleDomainRule implements Rule
{
    private const MAX = __MAX__;

    private const SHARED = ['Common', 'Shared'];

    public function getNodeType(): string
    {
        return CollectedDataNode::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        $classes = [];
        foreach ($node->get(WorkflowDepsCollector::class) as $file => $rows) {
            foreach ($rows as [$name, $line, $refs]) {
                $classes[$name] = [$file, $line, $refs];
            }
        }
        $errors = [];
        foreach ($classes as $name => [$file, $line]) {
            if (!str_ends_with($name, 'Workflow')) {
                continue;
            }
            $domains = self::domains($name, $classes);
            if ($domains !== null && count($domains) <= self::MAX) {
                $errors[] = RuleErrorBuilder::message(sprintf(
                    '%s with its helpers depends on %s — a scenario of one domain belongs in its service or Command; a workflow — when two or more domains take part (workflow-single-domain)',
                    $name,
                    $domains === [] ? 'no domain' : 'one domain (' . $domains[0] . ')',
                ))
                    ->identifier('devFramework.candidate.workflowSingleDomain')->file($file)->line($line)->build();
            }
        }

        return $errors;
    }

    /**
     * Domains the workflow and its helpers reference; null — a helper was not analyzed in this run.
     *
     * @param array<string, array{string, int, list<string>}> $classes
     *
     * @return list<string>|null
     */
    private static function domains(string $workflow, array $classes): ?array
    {
        $root = substr($workflow, 0, (int) strpos($workflow, '\\Workflows\\'));
        $folder = substr($workflow, 0, (int) strrpos($workflow, '\\')) . '\\';
        $domain = '/^' . preg_quote($root . '\\Domains\\', '/') . '([^\\\\]+)\\\\/';
        $domains = [];
        $queue = [$workflow];
        $seen = [$workflow => true];
        while ($queue !== []) {
            foreach ($classes[array_pop($queue)][2] as $ref) {
                if (preg_match($domain, $ref, $m) === 1) {
                    $domains[$m[1]] = !in_array($m[1], self::SHARED, true);
                } elseif (str_starts_with($ref, $folder) && !str_ends_with($ref, 'Workflow') && !isset($seen[$ref])) {
                    if (!isset($classes[$ref])) {
                        return null;
                    }
                    $seen[$ref] = true;
                    $queue[] = $ref;
                }
            }
        }

        return array_keys(array_filter($domains));
    }
}
"""


def _php_max() -> str:
    return "[" + ", ".join(f"'{k}' => {v}" for k, v in METRICS.items()) + "]"


def render_metric_rules(namespace: str) -> dict[str, str]:
    """Structure metric rules (candidates, `lint.py php` only): class name → code (`core/style.md`, «Code form»)."""
    return {METRICS_RULE: _METRICS_RULE_PHP.replace("__NS__", namespace).replace("__MAX__", _php_max()),
            CHAIN_RULE: _CHAIN_RULE_PHP.replace("__NS__", namespace).replace("__MAX__", str(METRICS["chain"])),
            WORKFLOW_DEPS_COLLECTOR: _WORKFLOW_DEPS_COLLECTOR_PHP.replace("__NS__", namespace),
            WORKFLOW_DOMAINS_RULE: _WORKFLOW_DOMAINS_RULE_PHP.replace("__NS__", namespace).replace("__MAX__", str(METRICS["workflow-domains"]))}


def own_rule_names(profile=None) -> tuple[str, ...]:
    """Own rules: of the profiles, specific first (`OWN_RULES`), then shared PHP rules."""
    return tuple(n for p in reversed(chain(profile)) for n in getattr(p, "OWN_RULES", {})) + (TX_RULE, PARAM_RULE, WORKFLOW_RULE, CATCH_RULE)


def render_own_rules(namespace: str, profile=None) -> dict[str, str]:
    """Own phpstan rules: class name → code."""
    render = {TX_RULE: render_tx_rule, PARAM_RULE: render_param_rule, WORKFLOW_RULE: render_workflow_rule,
              CATCH_RULE: render_catch_rule}
    for p in chain(profile):
        render.update(getattr(p, "OWN_RULES", {}))
    return {name: render[name](namespace) for name in own_rule_names(profile)}


def includes(profile=None) -> list[str]:
    """phpstan extensions of the profiles (`INCLUDES`: package/path.neon)."""
    return [i for p in chain(profile) for i in getattr(p, "INCLUDES", [])]


# neon `parameters` entries of module php; profiles add theirs before them (`NEON`), section notes — `NEON_NOTES`
SECTIONS = ('disallowedClasses', 'disallowedStaticCalls', 'disallowedMethodCalls', 'disallowedFunctionCalls')
NEON = {"disallowedFunctionCalls": """        -
            function:
                - 'dd()'
                - 'dump()'
                - 'var_dump()'
                - 'ray()'
            message: 'debug output in code — remove it; diagnostics — a logger (php/checklist.md#debug-output)'
        -
            function: 'print_r()'
            message: 'debug output in code — remove it; print_r($x, true) returns a string and is allowed (php/checklist.md#debug-output)'
            allowParamsAnywhere:
                2: true
"""}


def render_neon(arch_class: str, profile=None, metrics: bool = False, project=None) -> str:
    """phpstan rules config; `metrics` — plus the structure metric candidates (`render_metric_rules`, the `lint.py php` run only);
    `project` — the project root for profile settings read from the project config (`neon_services` of a profile)."""
    ns = arch_class.rsplit(chr(92), 1)[0]
    profiles = chain(profile)
    metric_rules = (f"    # structure metrics — candidates for the reviewer, not findings (core/style.md, «Code form»)\n"
                    f"    - {ns}\\{METRICS_RULE}\n    - {ns}\\{CHAIN_RULE}\n"
                    f"    # a workflow that with its helpers references one domain (backend: architecture/layers.md)\n"
                    f"    - {ns}\\{WORKFLOW_DOMAINS_RULE}\n") if metrics else ""
    collector = (f"    -\n        class: {ns}\\{WORKFLOW_DEPS_COLLECTOR}\n        tags:\n            - phpstan.collector\n"
                 if metrics else "")  # a collector — a service with the tag (phpstan has no `collectors:` section)
    profile_rules = "".join(p.neon_rules(ns, project) for p in reversed(profiles) if hasattr(p, "neon_rules"))  # specific first
    profile_services = "".join(p.neon_services(ns, project) for p in profiles if hasattr(p, "neon_services"))
    params = ""
    for section in SECTIONS:
        entries = "".join(getattr(p, "NEON", {}).get(section, "") for p in profiles) + NEON.get(section, "")
        if entries:
            params += "".join(getattr(p, "NEON_NOTES", {}).get(section, "") for p in profiles) + f"    {section}:\n" + entries
    return f"""# Mechanical checklist rules for phpstan: built by the framework's PHP rules generator (lint.py php), edit the generator.
# Needs packages phpat/phpat and spaze/phpstan-disallowed-calls; each rule is verified with a known violation.

services:
    -
        class: {arch_class}
        tags:
            - phpat.test
{profile_services}{collector}
rules:
{profile_rules}    # side effect (dispatch, HTTP, notifier, cache…) in a TransactionManager::run() callback (backend: patterns/transactions.md)
    - {ns}\\{TX_RULE}
    # a public method parameter of an Infrastructure *Repository unused in its body — a missing query condition (backend: architecture/layers.md)
    - {ns}\\{PARAM_RULE}
    # a helper of a workflow folder (Support/, DTO/, assembler…) references a *Workflow of another folder (backend/checklist.md#domain-boundary)
    - {ns}\\{WORKFLOW_RULE}
    # an empty catch block — the error is lost (php/checklist.md#empty-catch)
    - {ns}\\{CATCH_RULE}
{metric_rules}
parameters:
{params}"""
