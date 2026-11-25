export interface ErrorContext {
  source: string
  // info Where it happened (a Vue lifecycle hook, a route); never user data or request bodies
  info?: string
}

export type ErrorSink = (error: unknown, context: ErrorContext) => void

// shortcut: writes to the console; upgrade when the project picks an error tracker — set its sink in the error-reporting plugin
let sink: ErrorSink = (error, context) => console.error(`[${context.source}]`, context.info ?? '', error)

/**
 * reportError The one point where caught and unhandled errors go to the tracker.
 *
 * Author: First Last <name@example.com>
 */
export function reportError(error: unknown, context: ErrorContext): void {
  sink(error, context)
}

export function setErrorSink(next: ErrorSink): void {
  sink = next
}
