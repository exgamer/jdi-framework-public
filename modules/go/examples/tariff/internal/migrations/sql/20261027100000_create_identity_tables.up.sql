CREATE SCHEMA IF NOT EXISTS identity;

CREATE TABLE identity.partners (
    id         bigserial PRIMARY KEY,
    is_active  boolean     NOT NULL DEFAULT TRUE,
    currency   char(3)     NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE identity.admins (
    id           bigserial PRIMARY KEY,
    system_roles jsonb       NOT NULL DEFAULT '[]',
    revoked_at   timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE identity.admin_permissions (
    admin_id   bigint       NOT NULL REFERENCES identity.admins (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    permission varchar(255) NOT NULL,
    PRIMARY KEY (admin_id, permission)
);

CREATE TABLE identity.admin_partners (
    admin_id   bigint NOT NULL REFERENCES identity.admins (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    partner_id bigint NOT NULL REFERENCES identity.partners (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    PRIMARY KEY (admin_id, partner_id)
);
