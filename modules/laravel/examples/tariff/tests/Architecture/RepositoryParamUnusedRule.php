<?php

declare(strict_types=1);

namespace Tests\Architecture;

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
