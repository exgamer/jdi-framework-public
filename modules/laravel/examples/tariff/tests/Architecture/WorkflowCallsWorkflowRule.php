<?php

declare(strict_types=1);

namespace Tests\Architecture;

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
