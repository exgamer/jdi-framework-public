<?php

declare(strict_types=1);

namespace Tests\Architecture;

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
