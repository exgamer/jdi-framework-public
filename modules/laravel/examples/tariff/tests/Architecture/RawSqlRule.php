<?php

declare(strict_types=1);

namespace Tests\Architecture;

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
