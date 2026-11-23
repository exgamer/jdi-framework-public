<?php

declare(strict_types=1);

namespace Tests\Architecture;

use PHPat\Selector\Selector;
use PHPat\Test\Builder\Rule;
use PHPat\Test\PHPat;

/**
 * Layer and domain boundaries of the subproject — checked by phpstan (phpat); built by the framework's PHP rules generator (lint.py php), edit the generator.
 *
 * @author Name Surname <name@example.com>
 */
final class LayersArchitecture
{
    private const ROOT = 'App';

    public function test_domain_does_not_know_outer_layers(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Domains'))
            ->shouldNotDependOn()
            ->classes(
                Selector::inNamespace(self::ROOT . '\Infrastructure'),
                Selector::inNamespace(self::ROOT . '\Entrypoints'),
                Selector::inNamespace(self::ROOT . '\Workflows'),
            )
            ->because('the domain does not know infrastructure (including Eloquent models), entry points and workflows — port in the domain, adapter in Infrastructure');
    }

    public function test_billing_does_not_know_other_domains(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Domains\Billing'))
            ->shouldNotDependOn()
            ->classes(
                Selector::inNamespace(self::ROOT . '\Domains\Identity'),
            )
            ->because('another domain — via a workflow or Common');
    }

    public function test_identity_does_not_know_other_domains(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Domains\Identity'))
            ->shouldNotDependOn()
            ->classes(
                Selector::inNamespace(self::ROOT . '\Domains\Billing'),
            )
            ->because('another domain — via a workflow or Common');
    }

    public function test_billing_tariff_does_not_know_other_modules(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Domains\Billing\Tariff'))
            ->shouldNotDependOn()
            ->classes(
                Selector::inNamespace(self::ROOT . '\Domains\Billing\VatRate'),
            )
            ->because('sibling module of domain Billing — interface at the consumer, DI wires it to the sibling; shared code of modules — Domains/Billing/Common');
    }

    public function test_billing_vat_rate_does_not_know_other_modules(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Domains\Billing\VatRate'))
            ->shouldNotDependOn()
            ->classes(
                Selector::inNamespace(self::ROOT . '\Domains\Billing\Tariff'),
            )
            ->because('sibling module of domain Billing — interface at the consumer, DI wires it to the sibling; shared code of modules — Domains/Billing/Common');
    }

    public function test_identity_admin_does_not_know_other_modules(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Domains\Identity\Admin'))
            ->shouldNotDependOn()
            ->classes(
                Selector::inNamespace(self::ROOT . '\Domains\Identity\Partner'),
            )
            ->because('sibling module of domain Identity — interface at the consumer, DI wires it to the sibling; shared code of modules — Domains/Identity/Common');
    }

    public function test_identity_partner_does_not_know_other_modules(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Domains\Identity\Partner'))
            ->shouldNotDependOn()
            ->classes(
                Selector::inNamespace(self::ROOT . '\Domains\Identity\Admin'),
            )
            ->because('sibling module of domain Identity — interface at the consumer, DI wires it to the sibling; shared code of modules — Domains/Identity/Common');
    }

    public function test_common_has_no_layer_dependencies(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Common'))
            ->shouldNotDependOn()
            ->classes(
                Selector::inNamespace(self::ROOT . '\Core'),
                Selector::inNamespace(self::ROOT . '\Domains'),
                Selector::inNamespace(self::ROOT . '\Entrypoints'),
                Selector::inNamespace(self::ROOT . '\Infrastructure'),
                Selector::inNamespace(self::ROOT . '\Workflows'),
            )
            ->because('Common is a shared vocabulary without layer dependencies');
    }

    public function test_workflow_does_not_call_workflow(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::classname('/^App\\\\Workflows\\\\.+Workflow$/', true))
            ->shouldNotDependOn()
            ->classes(Selector::classname('/^App\\\\Workflows\\\\.+Workflow$/', true))
            ->because('a workflow does not call another workflow — shared logic goes to domains');
    }

    public function test_entrypoint_does_not_know_infrastructure(): Rule
    {
        return PHPat::rule()
            ->classes(Selector::inNamespace(self::ROOT . '\Entrypoints'))
            ->shouldNotDependOn()
            ->classes(Selector::inNamespace(self::ROOT . '\Infrastructure'))
            ->because('an entry point goes via a service or workflow, DI wires the infrastructure; the response gets a domain entity, not an Eloquent model');
    }
}
