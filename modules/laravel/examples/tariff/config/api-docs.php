<?php

declare(strict_types=1);

return [
    // Схема API на GET /api-docs/openapi.json: true — локально и на стенде; на проде не задавать
    'enabled' => filter_var(env('API_DOCS_ENABLED', false), FILTER_VALIDATE_BOOLEAN),
];
