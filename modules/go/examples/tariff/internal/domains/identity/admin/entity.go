package admin

import (
	"slices"
	"time"
)

// Admin Администратор с правами на момент загрузки из БД; только для чтения
//
// Author: First Last <name@example.com>
type Admin struct {
	ID int64
	// SystemRoles Системные роли (super-admin)
	SystemRoles []string
	// Permissions Имена прав (parking.admin.tariffs.view и т. п.)
	Permissions []string
	// AllowedPartnerIDs Партнёры, чьи данные администратор видит и меняет
	AllowedPartnerIDs []int64
	// RevokedAt Доступ отозван; такой администратор не аутентифицируется
	RevokedAt *time.Time
}

// IsSuperAdmin Системная роль без ограничений по правам и партнёрам
func (a *Admin) IsSuperAdmin() bool {
	return slices.Contains(a.SystemRoles, SuperAdminRole)
}

// HasPermission Право выдано; у super-admin — любое
func (a *Admin) HasPermission(permission string) bool {
	return a.IsSuperAdmin() || slices.Contains(a.Permissions, permission)
}
