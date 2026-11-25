import { describe, expect, it, vi } from 'vitest'
import { reportError, setErrorSink } from './reportError'

describe('reportError', () => {
  it('passes the error and its context to the sink', () => {
    const sink = vi.fn()
    setErrorSink(sink)
    const error = new Error('boom')

    reportError(error, { source: 'vue', info: 'mounted hook' })

    expect(sink).toHaveBeenCalledWith(error, { source: 'vue', info: 'mounted hook' })
  })
})
