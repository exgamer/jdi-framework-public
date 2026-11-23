package postgrestest

// baseSchema Таблицы, которые в сервисе уже есть до миграций примера (README, «существующая схема»): миграции их только меняют
const baseSchema = `
CREATE SCHEMA IF NOT EXISTS parking;

CREATE TABLE IF NOT EXISTS parking.parkings (
	id BIGSERIAL PRIMARY KEY,
	is_active BOOLEAN NOT NULL DEFAULT TRUE,
	currency CHAR(3) NOT NULL,
	deleted_at TIMESTAMPTZ NULL
);

CREATE TABLE IF NOT EXISTS parking.tariffs (
	id BIGSERIAL PRIMARY KEY,
	parking_id BIGINT NOT NULL REFERENCES parking.parkings (id),
	name VARCHAR(255) NOT NULL,
	currency CHAR(3) NOT NULL,
	is_default BOOLEAN NOT NULL DEFAULT FALSE,
	grace_minutes INTEGER NOT NULL DEFAULT 0,
	price BIGINT NOT NULL,
	created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
	updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
	deleted_at TIMESTAMPTZ NULL
)`

// testMark Слово в имени БД, которое разрешает обвязке очищать таблицы
const testMark = "test"
