<?php

declare(strict_types=1);

return [
    // Без хранилища: `response()` поднимает session.store и у API без сессий
    'driver' => 'array',
];
