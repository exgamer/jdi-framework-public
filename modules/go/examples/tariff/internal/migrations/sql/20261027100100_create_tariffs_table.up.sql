CREATE SCHEMA IF NOT EXISTS billing;

CREATE TABLE billing.tariffs (
    id            bigserial PRIMARY KEY,
    -- Партнёр с тарифами не удаляется: тарифы нужны истории расчётов
    partner_id    bigint       NOT NULL REFERENCES identity.partners (id) ON UPDATE RESTRICT ON DELETE RESTRICT,
    name          varchar(255) NOT NULL,
    currency      char(3)      NOT NULL,
    grace_minutes integer      NOT NULL DEFAULT 0 CHECK (grace_minutes BETWEEN 0 AND 1440),
    price         bigint       NOT NULL CHECK (price > 0),
    is_default    boolean      NOT NULL DEFAULT FALSE,
    is_active     boolean      NOT NULL DEFAULT TRUE,
    created_at    timestamptz  NOT NULL DEFAULT now(),
    updated_at    timestamptz  NOT NULL DEFAULT now()
);

-- Список тарифов партнёра, новые первыми
CREATE INDEX tariffs_partner_id_id_index ON billing.tariffs (partner_id, id DESC);

-- Один тариф по умолчанию на партнёра: защита от параллельной смены
CREATE UNIQUE INDEX tariffs_partner_id_default_unique ON billing.tariffs (partner_id) WHERE is_default;
