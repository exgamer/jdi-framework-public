<?php

declare(strict_types=1);

namespace Tests\Unit\Infrastructure\Jwt;

use App\Domains\Identity\Admin\Exceptions\InvalidTokenException;
use App\Infrastructure\Jwt\Identity\Admin\JwtTokenVerifier;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Tests\Support\JwtTokens;

/**
 * JWT RS256 тестовыми ключами (tests/testdata): алгоритм, подпись, exp и sub.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class JwtTokenVerifierTest extends TestCase
{
    public function test_valid_token_gives_admin_and_guard(): void
    {
        $claims = $this->verifier()->verify(JwtTokens::admin(7));

        self::assertSame(7, $claims->adminId);
        self::assertSame(JwtTokens::GUARD, $claims->guardName);
    }

    public function test_numeric_sub_is_accepted(): void
    {
        self::assertSame(7, $this->verifier()->verify(JwtTokens::admin(7, ['sub' => 7]))->adminId);
    }

    /**
     * @return array<string, array{string}>
     */
    public static function rejectedTokens(): array
    {
        return [
            'other key' => [JwtTokens::admin(7, [], 'jwt_other.key')],
            'hs256 with public key as secret' => [JwtTokens::hs256WithPublicKey(7)],
            'expired' => [JwtTokens::admin(7, ['exp' => time() - 60])],
            'without exp' => [JwtTokens::admin(7, ['exp' => null])],
            'sub not a number' => [JwtTokens::admin(7, ['sub' => 'admin'])],
            'sub boolean' => [JwtTokens::admin(7, ['sub' => true])],
            'sub zero' => [JwtTokens::admin(7, ['sub' => 0])],
            'without guard' => [JwtTokens::admin(7, ['guardName' => null])],
            'garbage' => ['not.a.jwt'],
        ];
    }

    #[DataProvider('rejectedTokens')]
    public function test_rejects(string $token): void
    {
        $this->expectException(InvalidTokenException::class);

        $this->verifier()->verify($token);
    }

    private function verifier(): JwtTokenVerifier
    {
        $publicKey = (string) file_get_contents(__DIR__ . '/../../../testdata/jwt_test.pub');

        return new JwtTokenVerifier($publicKey, 0);
    }
}
