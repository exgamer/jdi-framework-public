<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\Entities;

use App\Domains\Identity\Admin\Enums\AdminSystemRoleEnum;
use DateTimeImmutable;

/**
 * Администратор с правами на момент загрузки из БД; только для чтения — записи администраторов ведёт сервис авторизации.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class Admin
{
    /**
     * @param list<AdminSystemRoleEnum> $systemRoles
     * @param ?DateTimeImmutable $revokedAt доступ отозван; такой администратор не аутентифицируется
     * @param list<string> $permissions имена прав (parking.admin.tariffs.view и т. п.)
     * @param list<int> $partnerIds партнёры, чьи данные администратор видит и меняет
     */
    public function __construct(
        public int $id,
        public array $systemRoles,
        public ?DateTimeImmutable $revokedAt,
        public array $permissions,
        public array $partnerIds,
    ) {
    }

    /**
     * Права и партнёры, загруженные отдельно от записи администратора.
     *
     * @param list<string> $permissions
     * @param list<int> $partnerIds
     */
    public function withAccess(array $permissions, array $partnerIds): self
    {
        return new self($this->id, $this->systemRoles, $this->revokedAt, $permissions, $partnerIds);
    }

    /**
     * Системная роль без ограничений по правам и партнёрам.
     */
    public function isSuperAdmin(): bool
    {
        return in_array(AdminSystemRoleEnum::SUPER_ADMIN, $this->systemRoles, true);
    }

    /**
     * Право выдано; у super-admin — любое.
     */
    public function hasPermission(string $permission): bool
    {
        return $this->isSuperAdmin() || in_array($permission, $this->permissions, true);
    }
}
