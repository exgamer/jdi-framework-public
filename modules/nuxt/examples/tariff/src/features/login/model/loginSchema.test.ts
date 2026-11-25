import { describe, expect, it } from 'vitest'
import { createLoginDefaults, loginSchema } from './loginSchema'

describe('loginSchema', () => {
  it('accepts an email and a password', () => {
    expect(loginSchema.safeParse({ email: 'admin@example.com', password: 'secret' }).success).toBe(true)
  })

  it('rejects the empty form on both fields', () => {
    const result = loginSchema.safeParse(createLoginDefaults())

    expect(result.error?.issues.map(issue => issue.path[0]).sort()).toEqual(['email', 'password'])
  })
})
