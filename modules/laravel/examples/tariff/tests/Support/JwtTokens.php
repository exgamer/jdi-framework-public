<?php

declare(strict_types=1);

namespace Tests\Support;

use Firebase\JWT\JWT;

/**
 * Токены сервиса авторизации для тестов: подпись тестовым ключом tests/testdata/jwt_test.key.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class JwtTokens
{
    public const GUARD = 'admin-api';

    /**
     * @param array<string, mixed> $override claims поверх стандартных; значение null — claim убирается
     */
    public static function admin(int $adminId, array $override = [], string $keyFile = 'jwt_test.key'): string
    {
        $now = time();
        $claims = ['sub' => (string) $adminId, 'guardName' => self::GUARD, 'iat' => $now, 'nbf' => $now, 'exp' => $now + 600];
        foreach ($override as $name => $value) {
            if ($value === null) {
                unset($claims[$name]);

                continue;
            }

            $claims[$name] = $value;
        }

        $key = (string) file_get_contents(__DIR__ . '/../testdata/' . $keyFile);

        return JWT::encode($claims, $key, 'RS256');
    }

    /**
     * Токен HS256 с публичным ключом сервиса как секретом: подмена алгоритма не должна пройти.
     */
    public static function hs256WithPublicKey(int $adminId): string
    {
        $now = time();
        $claims = ['sub' => (string) $adminId, 'guardName' => self::GUARD, 'iat' => $now, 'exp' => $now + 600];

        $publicKey = (string) file_get_contents(__DIR__ . '/../testdata/jwt_test.pub');

        return JWT::encode($claims, $publicKey, 'HS256');
    }
}
