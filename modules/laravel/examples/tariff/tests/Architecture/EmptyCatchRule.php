<?php

declare(strict_types=1);

namespace Tests\Architecture;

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
