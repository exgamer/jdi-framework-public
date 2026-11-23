<?php

declare(strict_types=1);

namespace App\Core\Exceptions;

/**
 * Значения входа нарушают правила — 422 с сообщением по каждому полю.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ValidationException extends AppException
{
    /**
     * @param array<string, string> $fields поле запроса => сообщение
     */
    public function __construct(
        public readonly array $fields,
    ) {
        parent::__construct('данные не прошли проверку');
    }

    public static function forField(string $field, string $message): self
    {
        return new self([$field => $message]);
    }
}
