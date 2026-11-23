<?php

declare(strict_types=1);

namespace Tests\Architecture;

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
