<?php

declare(strict_types=1);

namespace App\Infrastructure\Jwt\Identity\Admin;

use App\Domains\Identity\Admin\DTO\TokenClaimsDto;
use App\Domains\Identity\Admin\Exceptions\InvalidTokenException;
use App\Domains\Identity\Admin\Repositories\TokenVerifierInterface;
use Firebase\JWT\JWT;
use Firebase\JWT\Key;
use SensitiveParameter;
use Throwable;

/**
 * JWT сервиса авторизации по RS256: другой алгоритм (HS256, none) и токен без exp не принимаются;
 * sub — числом или строкой с положительным целым, guardName — guard, которым выпущен токен.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class JwtTokenVerifier implements TokenVerifierInterface
{
    private const ALGORITHM = 'RS256';

    /**
     * @param string $publicKey RSA-ключ сервиса авторизации, PEM
     * @param int $leewaySeconds допуск расхождения часов для exp, nbf, iat
     */
    public function __construct(
        private readonly string $publicKey,
        private readonly int $leewaySeconds,
    ) {
    }

    /**
     * @throws InvalidTokenException
     */
    public function verify(#[SensitiveParameter] string $token): TokenClaimsDto
    {
        // Допуск у firebase/php-jwt — статическое свойство; значение одно на процесс и от запроса не зависит
        JWT::$leeway = $this->leewaySeconds;

        try {
            $payload = JWT::decode($token, new Key($this->publicKey, self::ALGORITHM));
        } catch (Throwable $e) {
            throw new InvalidTokenException("jwt: {$e->getMessage()}", 0, $e);
        }

        // Библиотека проверяет exp, только если он есть
        if (! isset($payload->exp)) {
            throw new InvalidTokenException('jwt: exp is required');
        }

        $sub = $payload->sub ?? null;
        $adminId = is_int($sub) || is_string($sub) ? filter_var($sub, FILTER_VALIDATE_INT) : false;
        if ($adminId === false || $adminId <= 0) {
            throw new InvalidTokenException('jwt: sub is not a positive integer');
        }

        $guardName = $payload->guardName ?? null;
        if (! is_string($guardName)) {
            throw new InvalidTokenException('jwt: guardName is required');
        }

        return new TokenClaimsDto($adminId, $guardName);
    }
}
