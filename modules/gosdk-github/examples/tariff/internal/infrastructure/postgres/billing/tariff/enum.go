package tariff

// defaultTariffUniqueIndex Частичный уникальный индекс «у парковки не больше одного тарифа по умолчанию» (миграция 20261020100200)
const defaultTariffUniqueIndex = "tariffs_parking_id_default_unique"

// uniqueViolationCode SQLSTATE нарушения уникальности Postgres
const uniqueViolationCode = "23505"
