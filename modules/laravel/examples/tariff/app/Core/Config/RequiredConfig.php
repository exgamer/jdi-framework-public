<?php

declare(strict_types=1);

namespace App\Core\Config;

use App\Core\Exceptions\ServerConfigurationException;
use Illuminate\Contracts\Config\Repository;

/**
 * Чтение обязательных настроек компонента: проблемы копятся и выбрасываются разом (`throwIfInvalid()`),
 * без молчаливых умолчаний. Значение при ошибке — пустое, до `throwIfInvalid()` не используется.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class RequiredConfig
{
    /** @var list<string> */
    private array $problems = [];

    public function __construct(
        private readonly Repository $config,
    ) {
    }

    public function string(string $key): string
    {
        $value = $this->config->get($key);
        if (! is_string($value) || trim($value) === '') {
            $this->problems[] = "{$key}: required";

            return '';
        }

        return trim($value);
    }

    /**
     * Абсолютный http(s)-URL без хвостового `/`.
     */
    public function url(string $key): string
    {
        $value = $this->string($key);
        if ($value === '') {
            return '';
        }

        $scheme = parse_url($value, PHP_URL_SCHEME);
        $host = parse_url($value, PHP_URL_HOST);
        if (! in_array($scheme, ['http', 'https'], true) || ! is_string($host) || $host === '') {
            $this->problems[] = "{$key}: absolute http(s) URL expected";

            return '';
        }

        return rtrim($value, '/');
    }

    /**
     * Целое больше нуля (секунды, лимиты).
     */
    public function positiveInt(string $key): int
    {
        $value = filter_var($this->config->get($key), FILTER_VALIDATE_INT);
        if ($value === false || $value <= 0) {
            $this->problems[] = "{$key}: positive integer expected";

            return 0;
        }

        return $value;
    }

    /**
     * Целое от нуля (допуски, где 0 — отключено).
     */
    public function nonNegativeInt(string $key): int
    {
        $value = filter_var($this->config->get($key), FILTER_VALIDATE_INT);
        if ($value === false || $value < 0) {
            $this->problems[] = "{$key}: non-negative integer expected";

            return 0;
        }

        return $value;
    }

    /**
     * @throws ServerConfigurationException
     */
    public function throwIfInvalid(): void
    {
        if ($this->problems === []) {
            return;
        }

        throw new ServerConfigurationException('invalid configuration: ' . implode('; ', $this->problems));
    }
}
