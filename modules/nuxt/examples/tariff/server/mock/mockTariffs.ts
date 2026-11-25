import type { H3Event } from 'h3'
import type { MockTariff } from './fixtures'
import { seedTariffs } from './fixtures'
import { mockAccountByToken } from './mockIdentity'

const STORAGE_KEY = 'mock:tariffs'
const MAX_PER_PAGE = 100

/**
 * mockTariffs Stand-in for the admin tariff API: same paths, envelope and error body; data in Nitro memory storage.
 *
 * Author: First Last <name@example.com>
 */
export async function mockTariffs(event: H3Event, path: string) {
  const account = mockAccountByToken(getCookie(event, SESSION_COOKIE))
  if (!account) {
    return apiError(event, 401, 'unauthenticated', 'Sign in again')
  }

  const storage = useStorage()
  const tariffs = (await storage.getItem<MockTariff[]>(STORAGE_KEY)) ?? seedTariffs()
  const id = Number(path.split('/')[1])
  const tariff = tariffs.find(item => item.id === id)
  const can = (action: string) => account.session.permissions.includes(`parking.admin.tariffs.${action}`)

  if (path === 'tariffs' && event.method === 'GET') {
    const query = getQuery(event)
    const partnerId = Number(query.partner_id) || undefined
    const page = Number(query.page) || 1
    const perPage = Math.min(Number(query.per_page) || 20, MAX_PER_PAGE)
    const matching = tariffs.filter(item => partnerId === undefined || item.partner_id === partnerId)

    return { data: matching.slice((page - 1) * perPage, page * perPage), meta: { page, per_page: perPage, total: matching.length } }
  }

  if (path === 'tariffs' && event.method === 'POST') {
    if (!can('create')) {
      return apiError(event, 403, 'forbidden', 'No permission')
    }

    const body = await readBody<Omit<MockTariff, 'id' | 'is_default' | 'is_active'>>(event)
    if (tariffs.some(item => item.partner_id === body.partner_id && item.name === body.name)) {
      setResponseStatus(event, 422)

      return { error: { code: 'validation', message: 'Invalid fields', fields: { name: 'The partner already has a tariff with this name' } } }
    }

    const created = { ...body, id: Math.max(0, ...tariffs.map(item => item.id)) + 1, is_default: false, is_active: true }
    await storage.setItem(STORAGE_KEY, [...tariffs, created])
    setResponseStatus(event, 201)

    return { data: created }
  }

  if (!tariff) {
    return apiError(event, 404, 'not_found', 'Tariff not found')
  }

  if (event.method === 'GET') {
    return { data: tariff }
  }

  if (event.method === 'PATCH') {
    if (!can('update')) {
      return apiError(event, 403, 'forbidden', 'No permission')
    }

    const body = await readBody<Partial<Pick<MockTariff, 'name' | 'grace_minutes'>>>(event)
    const updated = { ...tariff, name: body.name ?? tariff.name, grace_minutes: body.grace_minutes ?? tariff.grace_minutes }
    await storage.setItem(STORAGE_KEY, tariffs.map(item => item.id === id ? updated : item))

    return { data: updated }
  }

  if (event.method === 'DELETE') {
    if (!can('delete')) {
      return apiError(event, 403, 'forbidden', 'No permission')
    }

    await storage.setItem(STORAGE_KEY, tariffs.filter(item => item.id !== id))
    setResponseStatus(event, 204)

    return null
  }

  return apiError(event, 405, 'method_not_allowed', 'Method not allowed')
}
