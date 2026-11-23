<?php

declare(strict_types=1);

use App\Providers\AppServiceProvider;
use App\Providers\AuthServiceProvider;
use App\Providers\BillingServiceProvider;
use App\Providers\IdentityServiceProvider;

return [
    AppServiceProvider::class,
    BillingServiceProvider::class,
    IdentityServiceProvider::class,
    AuthServiceProvider::class,
];
