<script setup lang="ts" generic="T extends { id: number }">
// UiTable Kit table: columns by prop, a cell slot per column key (`#cell-<key>`), rows keyed by id.
// Author: First Last <name@example.com>
import type { UiTableColumn } from './UiTableColumn'

const props = defineProps<{
  caption: string
  columns: readonly UiTableColumn[]
  rows: readonly T[]
  busy?: boolean
}>()

defineSlots<Record<`cell-${string}`, (props: { row: T }) => unknown>>()
</script>

<template>
  <div class="ui-table__scroll">
    <table
      class="ui-table"
      :aria-busy="props.busy || undefined"
    >
      <caption class="visually-hidden">
        {{ props.caption }}
      </caption>
      <thead>
        <tr>
          <th
            v-for="column in props.columns"
            :key="column.key"
            scope="col"
            :class="`ui-table__cell--${column.align ?? 'start'}`"
          >
            {{ column.label }}
          </th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="row in props.rows"
          :key="row.id"
        >
          <td
            v-for="column in props.columns"
            :key="column.key"
            :class="`ui-table__cell--${column.align ?? 'start'}`"
          >
            <slot
              :name="`cell-${column.key}`"
              :row="row"
            >
              {{ row[column.key as keyof T] }}
            </slot>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.ui-table__scroll {
  overflow-x: auto;
}

.ui-table {
  width: 100%;
  border-collapse: collapse;
  background: var(--color-surface);
}

.ui-table[aria-busy] {
  opacity: 0.6;
}

th,
td {
  padding: var(--space-3) var(--space-4);
  border-bottom: var(--border-width) solid var(--color-border);
}

th {
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-bold);
}

.ui-table__cell--start {
  text-align: start;
}

.ui-table__cell--end {
  text-align: end;
}
</style>
