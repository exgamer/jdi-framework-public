import { describe, expect, it } from 'vitest'
import { safeReturnPath } from './returnPath'

describe('safeReturnPath', () => {
  it('keeps a relative path with its query', () => {
    expect(safeReturnPath('/tariffs?page=2')).toBe('/tariffs?page=2')
  })

  it.each(['https://evil.example', '//evil.example', '/\\evil.example', 'tariffs', 42, undefined])(
    'rejects %j',
    (value) => {
      expect(safeReturnPath(value, '/tariffs')).toBe('/tariffs')
    }
  )
})
