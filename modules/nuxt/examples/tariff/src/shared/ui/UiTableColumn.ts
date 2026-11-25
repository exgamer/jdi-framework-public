/**
 * UiTableColumn A column of UiTable; `key` names the row field and the `#cell-<key>` slot.
 *
 * Author: First Last <name@example.com>
 */
export interface UiTableColumn {
  key: string
  label: string
  align?: 'start' | 'end'
}
