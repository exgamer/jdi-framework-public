<?php

declare(strict_types=1);

namespace Tests\Architecture;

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
