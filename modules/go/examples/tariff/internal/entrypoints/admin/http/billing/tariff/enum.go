package tariff

const (
	defaultPerPage = 20
	maxNameLength  = 255
	maxPrice       = 100_000_000
)

// Ключи полей в ошибке 422: те же, что в JSON входа и параметрах запроса
const (
	idParam           = "id"
	partnerIDField    = "partner_id"
	nameField         = "name"
	graceMinutesField = "grace_minutes"
)

// graceMinutesMessage Ошибка по graceMinutesField; аргумент — tariffdomain.MaxGraceMinutes
const graceMinutesMessage = "доп. время — от 0 до %d минут"
