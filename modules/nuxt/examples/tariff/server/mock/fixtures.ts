// Fixture data of the mock API (NUXT_MOCK_API=true): two accounts and a page and a half of tariffs

export const MOCK_ACCOUNTS = [
  {
    email: 'admin@example.com',
    password: 'admin',
    token: 'mock-admin',
    session: {
      admin: { id: 1, name: 'Dana Admin' },
      permissions: ['parking.admin.tariffs.view', 'parking.admin.tariffs.create', 'parking.admin.tariffs.update', 'parking.admin.tariffs.delete']
    }
  },
  {
    email: 'viewer@example.com',
    password: 'viewer',
    token: 'mock-viewer',
    session: { admin: { id: 2, name: 'Ilya Viewer' }, permissions: ['parking.admin.tariffs.view'] }
  }
]

export interface MockTariff {
  id: number
  partner_id: number
  name: string
  currency: 'KZT' | 'RUB' | 'USD'
  grace_minutes: number
  price: number
  is_default: boolean
  is_active: boolean
}

const NAMES = ['Day', 'Night', 'Weekend', 'Hourly', 'Event', 'Resident', 'Short stay', 'Long stay']

export function seedTariffs(): MockTariff[] {
  return Array.from({ length: 28 }, (_, index) => ({
    id: index + 1,
    partner_id: (index % 3) + 1,
    name: `${NAMES[index % NAMES.length]} ${Math.floor(index / NAMES.length) + 1}`,
    currency: index % 5 === 0 ? 'USD' : 'KZT',
    grace_minutes: (index % 4) * 5,
    price: 20_000 + index * 2_500,
    is_default: index < 3,
    is_active: index % 7 !== 6
  }))
}
