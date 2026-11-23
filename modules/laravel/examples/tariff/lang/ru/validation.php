<?php

declare(strict_types=1);

// Сообщения правил, которые используют FormRequest сервиса; новое правило в rules() — строка здесь
return [
    'array' => ':attribute должен быть массивом',
    'distinct' => ':attribute повторяется',
    'enum' => 'значение :attribute не из допустимых',
    'integer' => ':attribute должен быть целым числом',
    'list' => ':attribute должен быть списком',
    'max' => [
        'array' => ':attribute — не больше :max элементов',
        'numeric' => ':attribute должен быть не больше :max',
        'string' => ':attribute — не длиннее :max символов',
    ],
    'min' => [
        'array' => ':attribute — не меньше :min элементов',
        'numeric' => ':attribute должен быть не меньше :min',
    ],
    'required' => ':attribute обязателен',
    'string' => ':attribute должен быть строкой',
];
