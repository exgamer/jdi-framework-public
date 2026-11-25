/**
 * formatGrace Grace time after payment as text; 0 — none.
 *
 * Author: First Last <name@example.com>
 */
export function formatGrace(minutes: number): string {
  return minutes > 0 ? `${minutes} min` : 'None'
}
