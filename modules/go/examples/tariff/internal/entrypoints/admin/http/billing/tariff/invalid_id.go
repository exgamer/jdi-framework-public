package tariff

// invalidIDFields Сообщение клиенту на id пути не числом, ≤ 0 или больше bigint
func invalidIDFields() map[string]string {
	return map[string]string{idParam: "id должен быть положительным целым числом"}
}
