package tariff

// idParam Параметр пути с ID тарифа; тот же ключ — у ошибки 422 по нему
const idParam = "id"

// invalidIDMessage Ошибка 422 по idParam: id пути не положительное целое
const invalidIDMessage = "id должен быть положительным целым числом"

// currencyRule Своё правило валидации валюты: допустимые значения — common.Currency.IsValid
const currencyRule = "currency"
