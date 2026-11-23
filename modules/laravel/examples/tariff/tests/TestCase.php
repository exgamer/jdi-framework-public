<?php

declare(strict_types=1);

namespace Tests;

use Illuminate\Foundation\Testing\TestCase as BaseTestCase;

/**
 * Приложение из bootstrap/app.php с тестовым ключом JWT (tests/testdata): ключ сервиса авторизации в тестах — свой.
 *
 * @author Имя Фамилия <name@example.com>
 */
abstract class TestCase extends BaseTestCase
{
    protected function setUp(): void
    {
        parent::setUp();

        $publicKey = (string) file_get_contents(__DIR__ . '/testdata/jwt_test.pub');
        config(['auth.admin_jwt.public_key_base64' => base64_encode($publicKey)]);
    }
}
