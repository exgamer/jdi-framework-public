# cityparking

The price-limit registry of partners — a stub of the `/jdi-audit` reference system: limits are kept in memory, every
`/api/v1/` route requires a caller's bearer token (`CITYPARKING_CLIENT_TOKENS`, one per calling service). The partner
portal pushes approved limits to `POST /callbacks/portal/price-limit`, signed with HMAC-SHA256 of the body
(`CITYPARKING_PORTAL_SECRET`).
