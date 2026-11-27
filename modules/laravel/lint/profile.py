"""Analyzer profile of module laravel for the PHP engine (`tools/lint/lint.py php`, engine — module `php`: `modules/php/lint/`;
slot `lint.engine`; picked by the project's modules — `laravel` in the list or detected).

Laravel rules over shared PHP (`modules/php/lint/php_rules.py`): own phpstan rules (`OWN_RULES`: state field bypassing a
transition, Eloquent relation, non-literal raw SQL, Request bounds, a catch that only logs), neon entries (`NEON`: DB/Auth/Http/Storage/Cache/Mail
facades, DB::transaction() outside the manager, App::make()/app()/resolve(), auth(), env() outside configs, Illuminate
dd()/dump()), phpat wording about Eloquent models (`arch`) and routes (`check` — `php_routes.py`: middleware alias, id
constraint, 403 under can:/Authorize, auth next to authenticated routes, throttle on login-like routes; with a profile over it that sets `ROUTES` — its route rules too; then line rules on the Laravel root folders
`config/`, `database/`, `bootstrap/`, `resources/` outside the subproject — `root_greps`). The profile's rules
table — `RULES.md` next to it; example — `examples/tariff/` (profile `laravel`), stand — `php-check/`, proof —
`maintain/tools/check/lint-proof/php.py laravel`.
"""
from __future__ import annotations
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import php_routes  # noqa: E402


def arch(rr: str) -> dict[str, str]:
    """phpat class parts: Infrastructure includes Eloquent models — the domain and the response do not know them."""
    return {
        "entry_why": "an entry point goes via a service or workflow, DI wires the infrastructure; the response gets a domain entity, not an Eloquent model",
        "domain_why": "the domain does not know infrastructure (including Eloquent models), entry points and workflows",
    }


STATUS_RULE = "StatusSetDirectlyRule"
RELATION_RULE = "EloquentRelationRule"

_STATUS_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr\Array_;
use PhpParser\Node\Expr\Assign;
use PhpParser\Node\Expr\MethodCall;
use PhpParser\Node\Expr\NullsafeMethodCall;
use PhpParser\Node\Expr\PropertyFetch;
use PhpParser\Node\Expr\StaticCall;
use PhpParser\Node\Identifier;
use PhpParser\Node\Name;
use PhpParser\Node\Scalar\String_;
use PHPStan\Analyser\Scope;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;
use PHPStan\Type\ObjectType;
use PHPStan\Type\Type;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag status-set-directly: a state field (status, is_default) is written only by a model method or a repository method
 * of a specific transition — a model property write, setAttribute() and a key in the fill()/update()/create()… array of a
 * model, builder or repository outside model classes, *Repository and *Factory (initial status on creation —
 * backend: architecture/entity.md). Tests and database/ are not checked.
 *
 * @implements Rule<Node\Expr>
 */
final class StatusSetDirectlyRule implements Rule
{
    private const FIELDS = ['status', 'is_default'];

    private const WRITE_METHODS = [
        'fill', 'forcefill', 'update', 'updatebyid', 'create', 'forcecreate', 'updateorcreate', 'firstorcreate',
        'firstornew', 'updateorinsert', 'insert', 'upsert', 'setattribute',
    ];

    private const STORAGE = [
        'Illuminate\Database\Eloquent\Model',
        'Illuminate\Database\Eloquent\Builder',
        'Illuminate\Database\Eloquent\Relations\Relation',
        'Illuminate\Database\Query\Builder',
    ];

    public function getNodeType(): string
    {
        return Node\Expr::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        $file = str_replace('\\', '/', $scope->getFile());
        if (str_contains($file, '/tests/') || str_contains($file, '/database/')) {
            return [];
        }
        $class = $scope->getClassReflection();
        if ($class !== null && ($class->is(self::STORAGE[0]) || str_ends_with($class->getName(), 'Repository')
            || str_ends_with($class->getName(), 'Factory'))) {
            return [];
        }
        $field = $this->writtenField($node, $scope);
        if ($field === null) {
            return [];
        }

        return [
            RuleErrorBuilder::message(sprintf('%s written bypassing a transition — only a model method or a repository method of a specific transition (status-set-directly)', $field))
                ->identifier('devFramework.statusSetDirectly')
                ->build(),
        ];
    }

    private function writtenField(Node $node, Scope $scope): ?string
    {
        if ($node instanceof Assign && $node->var instanceof PropertyFetch && $node->var->name instanceof Identifier) {
            $name = $node->var->name->toString();

            return in_array($name, self::FIELDS, true) && $this->isStorage($scope->getType($node->var->var)) ? $name : null;
        }
        if (!($node instanceof MethodCall || $node instanceof NullsafeMethodCall || $node instanceof StaticCall)
            || !$node->name instanceof Identifier || !in_array(strtolower($node->name->toString()), self::WRITE_METHODS, true)) {
            return null;
        }
        $receiver = $node instanceof StaticCall
            ? ($node->class instanceof Name ? new ObjectType($scope->resolveName($node->class)) : null)
            : $scope->getType($node->var);
        if ($receiver === null || !$this->isStorage($receiver)) {
            return null;
        }
        $args = array_values(array_filter($node->args, static fn ($a): bool => $a instanceof Node\Arg));
        if (strtolower($node->name->toString()) === 'setattribute') {
            $first = $args[0]->value ?? null;

            return $first instanceof String_ && in_array($first->value, self::FIELDS, true) ? $first->value : null;
        }
        foreach ($args as $arg) {
            $found = $this->fieldInArray($arg->value);
            if ($found !== null) {
                return $found;
            }
        }

        return null;
    }

    private function fieldInArray(Node\Expr $expr): ?string
    {
        if (!$expr instanceof Array_) {
            return null;
        }
        foreach ($expr->items as $item) {
            if ($item->key instanceof String_ && in_array($item->key->value, self::FIELDS, true)) {
                return $item->key->value;
            }
            $nested = $this->fieldInArray($item->value);
            if ($nested !== null) {
                return $nested;
            }
        }

        return null;
    }

    private function isStorage(Type $type): bool
    {
        foreach (self::STORAGE as $storage) {
            if ((new ObjectType($storage))->isSuperTypeOf($type)->yes()) {
                return true;
            }
        }
        foreach ($type->getObjectClassNames() as $name) {
            if (str_ends_with($name, 'Repository') || str_ends_with($name, 'RepositoryInterface')) {
                return true;
            }
        }

        return false;
    }
}
"""

_RELATION_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr\MethodCall;
use PhpParser\Node\Expr\Variable;
use PhpParser\Node\Identifier;
use PhpParser\NodeFinder;
use PHPStan\Analyser\Scope;
use PHPStan\Node\InClassMethodNode;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;
use PHPStan\Type\ObjectType;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag model-has-eloquent-relations: an Eloquent model has no relation methods — a method returns Relation
 * (by declared type) or calls $this->hasMany()/belongsTo()/… Tests are not checked.
 *
 * @implements Rule<InClassMethodNode>
 */
final class EloquentRelationRule implements Rule
{
    private const RELATION_BUILDERS = [
        'hasone', 'hasmany', 'belongsto', 'belongstomany', 'hasonethrough', 'hasmanythrough',
        'morphto', 'morphone', 'morphmany', 'morphtomany', 'morphedbymany',
    ];

    public function getNodeType(): string
    {
        return InClassMethodNode::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        if (str_contains(str_replace('\\', '/', $scope->getFile()), '/tests/')) {
            return [];
        }
        $class = $node->getClassReflection();
        if (!$class->is('Illuminate\Database\Eloquent\Model')) {
            return [];
        }
        $method = $node->getMethodReflection();
        $returns = (new ObjectType('Illuminate\Database\Eloquent\Relations\Relation'))
            ->isSuperTypeOf($method->getVariants()[0]->getReturnType())->yes();
        $builds = (new NodeFinder())->findFirst($node->getOriginalNode()->stmts ?? [], static fn (Node $n): bool => $n instanceof MethodCall
            && $n->var instanceof Variable && $n->var->name === 'this'
            && $n->name instanceof Identifier && in_array(strtolower($n->name->toString()), self::RELATION_BUILDERS, true)) !== null;
        if (!$returns && !$builds) {
            return [];
        }

        return [
            RuleErrorBuilder::message(sprintf('%s::%s() — Eloquent relation in a model; load related data with a repository method (model-has-eloquent-relations)', $class->getName(), $method->getName()))
                ->identifier('devFramework.modelHasEloquentRelations')
                ->build(),
        ];
    }
}
"""


RAW_RULE = "RawSqlRule"

_RAW_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr\MethodCall;
use PhpParser\Node\Expr\NullsafeMethodCall;
use PhpParser\Node\Expr\StaticCall;
use PhpParser\Node\Identifier;
use PHPStan\Analyser\Scope;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag sql-injection: the SQL of DB::raw()/->whereRaw()/->selectRaw()/…Raw() is a literal; values — bindings (second
 * argument). A first argument that is not a constant string (variable, interpolation, concatenation with a variable) is a finding.
 *
 * @implements Rule<Node\Expr>
 */
final class RawSqlRule implements Rule
{
    private const RAW = [
        'raw', 'selectraw', 'whereraw', 'orwhereraw', 'havingraw', 'orhavingraw', 'orderbyraw', 'groupbyraw', 'fromraw',
        'wherenotraw', 'orwherenotraw', 'joinraw', 'updateraw',
    ];

    public function getNodeType(): string
    {
        return Node\Expr::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        if (!$node instanceof MethodCall && !$node instanceof NullsafeMethodCall && !$node instanceof StaticCall) {
            return [];
        }
        if (!$node->name instanceof Identifier || !in_array(strtolower($node->name->toString()), self::RAW, true)) {
            return [];
        }
        $args = $node->getArgs();
        if ($args === [] || $scope->getType($args[0]->value)->getConstantStrings() !== []) {
            return [];
        }

        return [
            RuleErrorBuilder::message(sprintf('%s() with SQL that is not a literal — values go as bindings, not into the SQL text (sql-injection)', $node->name->toString()))
                ->identifier('devFramework.rawSqlNotLiteral')
                ->build(),
        ];
    }
}
"""


REQUEST_RULE = "RequestRulesRule"

_REQUEST_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr;
use PhpParser\Node\Expr\Array_;
use PhpParser\Node\Expr\BinaryOp\Concat;
use PhpParser\Node\Expr\StaticCall;
use PhpParser\Node\Identifier;
use PhpParser\Node\Scalar\String_;
use PhpParser\NodeFinder;
use PHPStan\Analyser\Scope;
use PHPStan\Node\InClassNode;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Validation arrays of a *Request class (string key => rule list or 'a|b' string), only fully literal lists (a spread,
 * variable or call result — the field is skipped):
 * request-missing-bounds — string/array/integer/numeric without max:, size:, between:, in:, Rule::in|enum, digits, uuid, date
 * (a rule object on a number — may bound it, skipped); an id (id, *_id, *_ids.*) not integer or without a lower bound
 * (rule object, min:, gt:); status-in-update-request — a status/state or is_default key in *UpdateRequest/*PatchRequest. Tests are not checked.
 *
 * @implements Rule<InClassNode>
 */
final class RequestRulesRule implements Rule
{
    private const TYPED = ['string', 'array', 'integer', 'numeric'];

    private const BOUNDS = [
        'max', 'size', 'between', 'in', 'digits', 'digits_between', 'lt', 'lte', 'uuid', 'ulid', 'date', 'date_format',
        'regex', 'boolean', '#bound',
    ];

    public function getNodeType(): string
    {
        return InClassNode::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        if (str_contains(str_replace('\\', '/', $scope->getFile()), '/tests/')) {
            return [];
        }
        $name = $node->getClassReflection()->getName();
        $short = substr($name, (int) strrpos('\\' . $name, '\\'));
        if (!str_ends_with($short, 'Request')) {
            return [];
        }
        $update = preg_match('/(Update|Patch)Request$/', $short) === 1;
        $errors = [];
        foreach ($node->getOriginalNode()->getMethods() as $method) {
            foreach ((new NodeFinder())->findInstanceOf($method->stmts ?? [], Array_::class) as $array) {
                foreach ($array->items as $item) {
                    if (!$item->key instanceof String_) {
                        continue;
                    }
                    $rules = self::rules($item->value);
                    if ($rules === null) {
                        continue;
                    }
                    $key = $item->key->value;
                    $line = $item->getStartLine();
                    if ($update && preg_match('/(^|_)(status|state)$|^is_default$/', $key) === 1) {
                        $errors[] = RuleErrorBuilder::message(sprintf("'%s' in %s — a state changes by its own transition endpoint, not by update (status-in-update-request)", $key, $short))
                            ->identifier('devFramework.statusInUpdateRequest')->line($line)->build();
                    }
                    if (in_array(null, $rules, true)) {
                        continue;
                    }
                    $names = array_map(static fn (string $r): string => strtolower(explode(':', $r, 2)[0]), $rules);
                    if (preg_match('/(^|_)id$|_ids\.\*$/', $key) === 1 && array_intersect($names, ['string', 'uuid', 'ulid']) === []) {
                        if (!in_array('integer', $names, true) || array_intersect($names, ['#object', 'min', 'gt', 'gte']) === []) {
                            $errors[] = RuleErrorBuilder::message(sprintf("'%s' — an id is integer with a lower-bound rule (request-missing-bounds)", $key))
                                ->identifier('devFramework.requestMissingBounds')->line($line)->build();
                        }
                        continue;
                    }
                    $typed = array_values(array_intersect($names, self::TYPED));
                    if ($typed === [] || array_intersect($names, self::BOUNDS) !== []) {
                        continue;
                    }
                    if ($typed[0] !== 'string' && $typed[0] !== 'array' && in_array('#object', $names, true)) {
                        continue;
                    }
                    $errors[] = RuleErrorBuilder::message(sprintf("'%s' — %s without an upper bound (max:, between:, size:, in:) (request-missing-bounds)", $key, $typed[0]))
                        ->identifier('devFramework.requestMissingBounds')->line($line)->build();
                }
            }
        }

        return $errors;
    }

    /**
     * Rules of a field: a list of rule names with arguments ('#object' — a rule object, '#bound' — Rule::in/enum, null —
     * unknown element); null — not a rule value.
     *
     * @return list<string|null>|null
     */
    private static function rules(Expr $value): ?array
    {
        if ($value instanceof String_) {
            return preg_match('/^[a-z_]+(:[^|]*)?(\|[a-z_]+(:[^|]*)?)*$/', $value->value) === 1 ? explode('|', $value->value) : null;
        }
        if (!$value instanceof Array_) {
            return null;
        }
        $out = [];
        foreach ($value->items as $item) {
            $v = $item->value;
            if ($item->unpack || $item->key !== null) {
                $out[] = null;
            } elseif ($v instanceof String_) {
                $out[] = $v->value;
            } elseif ($v instanceof Concat) {
                $left = $v;
                while ($left instanceof Concat) {
                    $left = $left->left;
                }
                $out[] = $left instanceof String_ ? $left->value : null;
            } elseif ($v instanceof StaticCall && $v->name instanceof Identifier && in_array(strtolower($v->name->toString()), ['in', 'enum'], true)) {
                $out[] = '#bound';
            } elseif ($v instanceof StaticCall || $v instanceof Expr\New_) {
                $out[] = '#object';
            } else {
                $out[] = null;
            }
        }

        return $out;
    }
}
"""


LOG_CATCH_RULE = "CatchLogOnlyRule"

_LOG_CATCH_RULE_PHP = r"""<?php

declare(strict_types=1);

namespace __NS__;

use PhpParser\Node;
use PhpParser\Node\Expr\ArrowFunction;
use PhpParser\Node\Expr\ClassConstFetch;
use PhpParser\Node\Expr\Closure;
use PhpParser\Node\Expr\FuncCall;
use PhpParser\Node\Expr\MethodCall;
use PhpParser\Node\Expr\NullsafeMethodCall;
use PhpParser\Node\Expr\StaticCall;
use PhpParser\Node\Expr\Throw_;
use PhpParser\Node\Identifier;
use PhpParser\Node\Name;
use PhpParser\Node\Scalar\String_;
use PhpParser\Node\Stmt\Catch_;
use PhpParser\Node\Stmt\ClassLike;
use PhpParser\Node\Stmt\Function_;
use PhpParser\Node\Stmt\Return_;
use PhpParser\Node\Stmt\TryCatch;
use PhpParser\NodeFinder;
use PHPStan\Analyser\Scope;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;
use PHPStan\Type\ObjectType;

/**
 * Built by the framework's PHP rules generator (lint.py php), edit the generator.
 * Tag error-not-reported: a catch block that logs the error (Log::*(), logger(), a call on a Psr\Log\LoggerInterface)
 * and neither rethrows (throw, throw_if()/throw_unless()), reports it (report(), ->report()), returns an exception
 * object nor logs to a channel that reaches the error tracker — the error goes only to the log. Searched in the catch's
 * own statements (not in nested closures and try/catch). Not a finding: a catch of a specific exception class (not
 * Throwable/Exception/Error) whose log calls are all warning or lower. Tracker channels — from the project's
 * config/logging.php (driver sentry or sentry_logs, stacks with them; the default channel among them — every log call
 * counts). Tests are not checked.
 *
 * @implements Rule<Catch_>
 */
final class CatchLogOnlyRule implements Rule
{
    private const RETHROW = ['report', 'report_if', 'report_unless', 'throw_if', 'throw_unless'];

    private const LEVELS = ['emergency', 'alert', 'critical', 'error', 'warning', 'notice', 'info', 'debug', 'errorexception'];

    private const LOW = ['warning', 'notice', 'info', 'debug'];

    private const BROAD = ['throwable', 'exception', 'error'];

    /**
     * @param list<string> $trackerChannels
     */
    public function __construct(
        private readonly array $trackerChannels = [],
        private readonly bool $defaultReported = false,
    ) {
    }

    public function getNodeType(): string
    {
        return Catch_::class;
    }

    public function processNode(Node $node, Scope $scope): array
    {
        if (str_contains(str_replace('\\', '/', $scope->getFile()), '/tests/')) {
            return [];
        }
        $own = $this->own($node->stmts);
        $logger = new ObjectType('Psr\Log\LoggerInterface');
        $logs = array_values(array_filter($own, static fn (Node $n): bool => ($n instanceof StaticCall && $n->class instanceof Name && strtolower($n->class->getLast()) === 'log')
            || ($n instanceof FuncCall && $n->name instanceof Name && strtolower($n->name->toString()) === 'logger')
            || ($n instanceof MethodCall && $logger->isSuperTypeOf($scope->getType($n->var))->yes())));
        if ($logs === []) {
            return [];
        }
        $throwable = new ObjectType('Throwable');
        foreach ($own as $n) {
            if ($n instanceof Throw_
                || ($n instanceof FuncCall && $n->name instanceof Name && in_array(strtolower($n->name->toString()), self::RETHROW, true))
                || (($n instanceof MethodCall || $n instanceof NullsafeMethodCall || $n instanceof StaticCall)
                    && $n->name instanceof Identifier && strtolower($n->name->toString()) === 'report')
                || ($n instanceof Return_ && $n->expr !== null && $throwable->isSuperTypeOf($scope->getType($n->expr))->yes())
                || $this->toTracker($n, $scope)) {
                return [];
            }
        }
        if ($this->defaultReported && array_filter($logs, fn (Node $n): bool => !$this->channelCall($n)) !== []) {
            return [];
        }
        $specific = array_filter($node->types, static fn (Name $t): bool => in_array(strtolower(ltrim($t->toString(), '\\')), self::BROAD, true)) === [];
        $levels = [];
        foreach ($logs as $n) {
            if (($n instanceof StaticCall || $n instanceof MethodCall) && $n->name instanceof Identifier && in_array(strtolower($n->name->toString()), self::LEVELS, true)) {
                $levels[] = strtolower($n->name->toString());
            } elseif ($n instanceof FuncCall && $n->name instanceof Name && strtolower($n->name->toString()) === 'logger' && $n->getArgs() !== []) {
                $levels[] = 'debug';
            }
        }
        if ($specific && $levels !== [] && array_diff($levels, self::LOW) === []) {
            return [];
        }

        return [
            RuleErrorBuilder::message('catch only logs the error — report($e), or log to a channel that reaches the error tracker (error-not-reported)')
                ->identifier('devFramework.errorNotReported')
                ->line($logs[0]->getStartLine())
                ->build(),
        ];
    }

    /**
     * Nodes of the catch's own statements: not inside nested closures, functions, classes and try/catch.
     *
     * @param array<Node> $nodes
     *
     * @return list<Node>
     */
    private function own(array $nodes): array
    {
        $out = [];
        foreach ($nodes as $n) {
            if ($n instanceof Closure || $n instanceof ArrowFunction || $n instanceof Function_ || $n instanceof ClassLike || $n instanceof TryCatch) {
                continue;
            }
            $out[] = $n;
            foreach ($n->getSubNodeNames() as $name) {
                $sub = $n->{$name};
                if ($sub instanceof Node) {
                    $out = array_merge($out, $this->own([$sub]));
                } elseif (is_array($sub)) {
                    $out = array_merge($out, $this->own(array_filter($sub, static fn (mixed $x): bool => $x instanceof Node)));
                }
            }
        }

        return $out;
    }

    private function channelCall(Node $n): bool
    {
        if (($n instanceof MethodCall || $n instanceof StaticCall) && $n->name instanceof Identifier
            && in_array(strtolower($n->name->toString()), ['channel', 'stack'], true)) {
            return true;
        }

        return $n instanceof MethodCall && $this->channelCall($n->var);
    }

    /** ->channel('<x>') / Log::stack([...]) with a channel that reaches the tracker: a literal or a class constant. */
    private function toTracker(Node $n, Scope $scope): bool
    {
        if ($this->trackerChannels === [] || !($n instanceof MethodCall || $n instanceof StaticCall) || !$n->name instanceof Identifier
            || !in_array(strtolower($n->name->toString()), ['channel', 'stack'], true)) {
            return false;
        }
        foreach ((new NodeFinder())->findInstanceOf($n->getArgs(), String_::class) as $channel) {
            if (in_array($channel->value, $this->trackerChannels, true)) {
                return true;
            }
        }
        foreach ((new NodeFinder())->findInstanceOf($n->getArgs(), ClassConstFetch::class) as $const) {
            $values = array_map(static fn ($t): string => $t->getValue(), $scope->getType($const)->getConstantStrings());
            $class = $scope->isInClass() ? $scope->getClassReflection() : null;
            if ($values === [] && $class !== null && $const->class instanceof Name && $const->name instanceof Identifier
                && in_array(strtolower($const->class->toString()), ['self', 'static'], true) && $class->hasConstant($const->name->toString())) {
                $expr = $class->getConstant($const->name->toString())->getValueExpr();  // an untyped constant: its declared value
                $values = $expr instanceof String_ ? [$expr->value] : [];
            }
            if (array_intersect($values, $this->trackerChannels) !== []) {
                return true;
            }
        }

        return false;
    }
}
"""


def tracker_channels(project) -> tuple[list[str], bool] | None:
    """Log channels of the project's `config/logging.php` that reach the error tracker: driver `sentry`/`sentry_logs` and
    stacks containing them; and whether the default channel (`'default' => env('LOG_CHANNEL', '<x>')` fallback) is one of
    them. None — no config or no such channel."""
    path = Path(project) / "config" / "logging.php" if project else None
    if not path or not path.is_file():
        return None
    src = php_routes.Source(path.read_text(encoding="utf-8"))
    code = src.code
    default = re.search(r"""(['"])default\1\s*=>\s*(?:env\(\s*(['"])\w+\2\s*,\s*)?(['"])([\w.-]+)\3""", code)
    top = re.search(r"""(['"])channels\1\s*=>\s*\[""", code)
    if not top:
        return None
    op = top.end() - 1
    d, drivers, members = src.depth[op] + 1, {}, {}
    for m in re.finditer(r"""(['"])([\w.-]+)\1\s*=>\s*\[""", code[op:src.close(op)]):
        at = op + m.end() - 1
        if src.depth[op + m.start()] != d:
            continue
        body = code[at:src.close(at)]
        drv = re.search(r"""(['"])driver\1\s*=>\s*(['"])(\w+)\2""", body)
        drivers[m.group(2)] = drv.group(3) if drv else ""
        inner = re.search(r"""(['"])channels\1\s*=>\s*(\[[^\]]*\]|explode\([^;]*?\)\s*\))""", body)
        if inner:
            lists = re.findall(r"""['"]([\w.,\s-]+)['"]""", inner.group(2))
            members[m.group(2)] = {x.strip() for v in lists for x in v.split(",") if x.strip()}
    tracker = {n for n, drv in drivers.items() if drv in ("sentry", "sentry_logs")}
    grew = True
    while grew:
        more = {n for n, ms in members.items() if drivers.get(n) == "stack" and ms & tracker} - tracker
        tracker |= more
        grew = bool(more)
    if not tracker:
        return None
    return sorted(tracker), bool(default and default.group(4) in tracker)


def render_status_rule(namespace: str) -> str:
    """Own phpstan rule: a state field written bypassing a transition (`modules/laravel/checklist.md#state`, O-28)."""
    return _STATUS_RULE_PHP.replace("__NS__", namespace)


def render_relation_rule(namespace: str) -> str:
    """Own phpstan rule: an Eloquent relation in a model (`modules/laravel/conventions.md#no-relations`)."""
    return _RELATION_RULE_PHP.replace("__NS__", namespace)


def render_raw_rule(namespace: str) -> str:
    """Own phpstan rule: SQL of a `…Raw()` call is not a literal (`modules/backend/checklist.md#injection-input`)."""
    return _RAW_RULE_PHP.replace("__NS__", namespace)


def render_log_catch_rule(namespace: str) -> str:
    """Own phpstan rule: a catch that only logs the error (`modules/laravel/checklist.md#error-reported`)."""
    return _LOG_CATCH_RULE_PHP.replace("__NS__", namespace)


def render_request_rule(namespace: str) -> str:
    """Own phpstan rule: Request validation bounds and state in an update Request (`modules/laravel/checklist.md#form-request`)."""
    return _REQUEST_RULE_PHP.replace("__NS__", namespace)


# Own phpstan rules of the profile: class name → code (namespace — argument)
OWN_RULES = {STATUS_RULE: render_status_rule, RELATION_RULE: render_relation_rule, RAW_RULE: render_raw_rule,
             REQUEST_RULE: render_request_rule, LOG_CATCH_RULE: render_log_catch_rule}


def neon_rules(ns: str, project=None) -> str:
    """Lines of the neon `rules:` section — before the shared PHP rules; `project` with tracker log channels in its
    `config/logging.php` — `CatchLogOnlyRule` goes to `neon_services` with them."""
    return (f"    # status/is_default bypassing a transition: model property, setAttribute(), key in fill()/update()/create()… outside the model and *Repository (laravel/checklist.md#state)\n"
            f"    - {ns}\\{STATUS_RULE}\n"
            f"    # Eloquent relation in a model: a method returns Relation or calls $this->hasMany()/belongsTo()/… (laravel/conventions.md#no-relations)\n"
            f"    - {ns}\\{RELATION_RULE}\n"
            f"    # SQL of DB::raw()/->whereRaw()/…Raw() not a literal — values as bindings (backend/checklist.md#injection-input)\n"
            f"    - {ns}\\{RAW_RULE}\n"
            f"    # Request: string/array/number without an upper bound, id not integer > 0, status or is_default in an update Request (laravel/checklist.md#form-request)\n"
            f"    - {ns}\\{REQUEST_RULE}\n"
            + ("" if tracker_channels(project) else
               f"    # a catch that logs the error (Log::*, logger()) without report() or rethrow (laravel/checklist.md#error-reported)\n"
               f"    - {ns}\\{LOG_CATCH_RULE}\n"))


def neon_services(ns: str, project=None) -> str:
    """neon `services:` entries: `CatchLogOnlyRule` with the tracker log channels of the project's `config/logging.php`."""
    found = tracker_channels(project)
    if not found:
        return ""
    channels, default = found
    return (f"    # a catch that logs the error without report() or rethrow; channels reaching the tracker — config/logging.php (laravel/checklist.md#error-reported)\n"
            f"    -\n        class: {ns}\\{LOG_CATCH_RULE}\n        arguments:\n"
            f"            - [{', '.join(repr(c) for c in channels)}]\n            - {'true' if default else 'false'}\n"
            f"        tags:\n            - phpstan.rules.rule\n")


# neon `parameters` entries (before those of the profiles over it and of module php) and notes above a section
NEON_NOTES = {"disallowedClasses": """    # Storage — only through Infrastructure (backend: architecture/layers.md): the DB facade outside Infrastructure, migrations and tests
    # is a finding; the facade itself is forbidden, since DB::transaction() goes through __callStatic and a method ban does not see it.
    # DB::transaction() outside the transaction manager (*TransactionManager.php) — disallowedStaticCalls below.
"""}
NEON = {
    "disallowedClasses": """        -
            class: 'Illuminate\\Support\\Facades\\DB'
            message: 'DB facade — only in Infrastructure (repository, transaction manager), migrations and tests; transaction — TransactionManagerInterface::run()'
            allowIn:
                - '*/Infrastructure/*'
                - '*/database/migrations/*'
                - '*/tests/*'
        -
            class: 'DB'
            message: 'DB facade (global alias DB) — only in Infrastructure (repository, transaction manager), migrations and tests; transaction — TransactionManagerInterface::run()'
            allowIn:
                - '*/Infrastructure/*'
                - '*/database/migrations/*'
                - '*/tests/*'
        -
            class: 'Illuminate\\Support\\Facades\\Auth'
            message: 'current user — $request->user() in the controller, passed to the domain and workflow as a value (laravel/checklist.md#auth)'
            allowExceptIn:
                - '*/Domains/*'
                - '*/Workflows/*'
        -
            class: 'Auth'
            message: 'Auth facade (global alias Auth): current user — $request->user() in the controller, passed to the domain and workflow as a value (laravel/checklist.md#auth)'
            allowExceptIn:
                - '*/Domains/*'
                - '*/Workflows/*'
        -
            # Http/Storage/Cache/Mail — Infrastructure adapters and Core clients; domain and workflow — through a port (laravel/conventions.md#facades)
            class:
                - 'Illuminate\\Support\\Facades\\Http'
                - 'Illuminate\\Support\\Facades\\Storage'
                - 'Illuminate\\Support\\Facades\\Cache'
                - 'Illuminate\\Support\\Facades\\Mail'
                - 'Http'
                - 'Storage'
                - 'Cache'
                - 'Mail'
            message: 'Http/Storage/Cache/Mail facade — only in Infrastructure adapters and Core clients; domain and workflow — through a port (laravel/conventions.md#facades)'
            allowExceptIn:
                - '*/Domains/*'
                - '*/Workflows/*'
""",
    "disallowedStaticCalls": """        -
            # the facade without larastan; with larastan the facade call resolves to the connection method
            method:
                - 'Illuminate\\Support\\Facades\\DB::transaction()'
                - 'Illuminate\\Database\\Connection::transaction()'
            message: 'transaction — only TransactionManagerInterface::run(); DB::transaction() — only in its *TransactionManager implementation (backend: patterns/transactions.md)'
            allowIn:
                - '*TransactionManager.php'
                - '*/database/migrations/*'
                - '*/tests/*'
        -
            method:
                - 'Illuminate\\Support\\Facades\\App::make()'
                - 'Illuminate\\Support\\Facades\\App::makeWith()'
            message: 'a dependency comes through the constructor, not from the container in business code (laravel/checklist.md#no-service-locator)'
            allowIn:
                - '*ServiceProvider.php'
                - '*/definitions.php'
                - '*/Providers/*'
                - '*/config/*'
                - '*/routes/*'
                - '*/commands.php'
                - '*/database/migrations/*'
                - '*/tests/*'
""",
    "disallowedMethodCalls": """        -
            method:
                - 'Illuminate\\*::dd()'
                - 'Illuminate\\*::dump()'
            message: 'debug output in code — remove it; diagnostics — a logger (php/checklist.md#debug-output)'
""",
    "disallowedFunctionCalls": """        -
            function:
                - 'app()'
                - 'resolve()'
            message: 'a dependency comes through the constructor, not from the container in business code'
            allowIn:
                - '*ServiceProvider.php'
                - '*/definitions.php'
                - '*/Providers/*'
                - '*/config/*'
                - '*/routes/*'
                - '*/commands.php'
                - '*/database/migrations/*'
                - '*/tests/*'
        -
            function:
                - 'auth()'
            message: 'current user — $request->user() in the controller, passed to the domain and workflow as a value (laravel/checklist.md#auth)'
            allowExceptIn:
                - '*/Domains/*'
                - '*/Workflows/*'
        -
            function:
                - 'env()'
            message: 'env() — only in config/*.php and a module config.php: after config:cache it returns null outside configs; in code — config() (laravel/checklist.md#env-config)'
            allowIn:
                - '*/config/*'
                - '*/config.php'
""",
}


ROOT_DIRS = ("config/", "database/", "bootstrap/", "resources/")  # Laravel root folders outside the subproject (`--sub app`)


def root_greps(sub: Path, profile: str, base) -> int:
    """Line rules whose `include` names a Laravel root folder (`config/database.php`, `database/migrations/*.php`,
    `bootstrap/app.php`) — on those folders of the project root (the nearest parent with `artisan`), outside the subproject:
    the engine's grep run sees only the subproject. Subproject is the root — nothing (the engine run covers it)."""
    import greps  # noqa: E402  — tools/lint on sys.path via php_routes
    top = next((d for d in sub.resolve().parents if (d / "artisan").is_file()), None)
    if top is None:
        return 0
    own = sub.resolve().relative_to(top).as_posix() + "/"
    rows = [r for r in greps.rows(profile) if any(g.removeprefix("*/").startswith(ROOT_DIRS) for g in r["include"])
            and not (r.get("diff_only") and not base)]
    files = greps.changed(top, ".", base) if base else greps._all(top)
    files = [f for f in files if f.startswith(ROOT_DIRS) and not f.startswith(own)]
    if not rows or not files:
        return 0
    print(f"== greps of the Laravel root ({', '.join(ROOT_DIRS)})", flush=True)
    return greps.check(top, rows, files)


def check(sub: Path, root: str, profile: str, base) -> int:
    """After phpstan: routes of the subproject (`php_routes.py`, parsing routes.php on the host, no PHP); `--base` — added lines;
    line rules of the Laravel root folders (`root_greps`)."""
    routes = php_routes.main([str(sub), root, "--profile", profile] + (["--base", base] if base else []))
    return root_greps(sub, profile, base) or routes
