import type { Currency, Tariff, TariffCreate, TariffPatch } from '../types/tariff'

// Wire shapes of the admin API (snake_case); mapped here so the rest of the app sees only Tariff

export interface TariffWire {
  id: number
  partner_id: number
  name: string
  currency: Currency
  grace_minutes: number
  price: number
  is_default: boolean
  is_active: boolean
}

export interface TariffListWire {
  data: TariffWire[]
  meta: { page: number, per_page: number, total: number }
}

export function fromWire(wire: TariffWire): Tariff {
  return {
    id: wire.id,
    partnerId: wire.partner_id,
    name: wire.name,
    currency: wire.currency,
    graceMinutes: wire.grace_minutes,
    price: wire.price,
    isDefault: wire.is_default,
    isActive: wire.is_active
  }
}

export function createToWire(body: TariffCreate) {
  return {
    partner_id: body.partnerId,
    name: body.name,
    currency: body.currency,
    grace_minutes: body.graceMinutes,
    price: body.price
  }
}

export function patchToWire(patch: TariffPatch) {
  return { name: patch.name, grace_minutes: patch.graceMinutes }
}
