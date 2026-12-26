<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { Printer } from 'lucide-vue-next'
import type { SectionCode, WeekDayPayload } from '@/types'
import { appState, switchViewingSection } from '@/stores/app'
import RoutineGrid from '@/components/RoutineGrid.vue'

const regular = computed(() => appState.regularRoutine)

const viewingSubsection = computed(() =>
  appState.viewingSection === appState.savedSection ? appState.savedSubsection : 'both'
)

const gridDays = computed<WeekDayPayload[]>(() => {
  if (!regular.value) return []
  return regular.value.days.map((d) => ({
    weekday: d.index,
    name: d.name,
    short: d.short,
    date: '',
    is_holiday: false,
    holiday_note: '',
    holiday_change_id: null,
    blocks: regular.value!.blocks.filter((b) => b.weekday === d.index),
    cts: [],
  }))
})

function printSheet() {
  window.print()
}
</script>

<template>
  <section class="regular-page">
    <header class="rt-toolbar">
      <div class="tb-top-row">
        <div class="tb-info">
          <h1 class="tb-title">Section {{ appState.viewingSection }}</h1>
          <div class="tb-week">Regular Weekly Template</div>
        </div>

        <div class="seg-group phone-only" role="group" aria-label="Switch section preview">
          <button
            v-for="sec in (['A', 'B', 'C'] as SectionCode[])"
            :key="`m-${sec}`"
            type="button"
            class="seg-btn"
            :class="{ active: appState.viewingSection === sec }"
            :aria-pressed="appState.viewingSection === sec"
            @click="switchViewingSection(sec)"
          >
            {{ sec }}
          </button>
        </div>
      </div>

      <div class="tb-controls no-print">
        <div class="seg-group desktop-flex" role="group" aria-label="Switch section preview">
          <button
            v-for="sec in (['A', 'B', 'C'] as SectionCode[])"
            :key="sec"
            type="button"
            class="seg-btn"
            :class="{ active: appState.viewingSection === sec }"
            :aria-pressed="appState.viewingSection === sec"
            @click="switchViewingSection(sec)"
          >
            {{ sec }}
          </button>
        </div>

        <span class="tb-sep desktop-print" aria-hidden="true"></span>

        <div class="week-tabs" role="tablist" aria-label="Routine view">
          <RouterLink to="/" class="w-tab">This / Next week</RouterLink>
          <span class="w-tab active">Regular</span>
        </div>

        <button type="button" class="sheet-btn sheet-btn-sm desktop-print" @click="printSheet">
          <Printer :size="15" /> Print A4
        </button>
        <button type="button" class="mode-btn phone-print" aria-label="Print A4 landscape" @click="printSheet">
          <Printer :size="15" />
        </button>
      </div>
    </header>

    <div v-if="!regular && appState.syncing" class="empty-state">
      <p style="margin: 0">Loading regular routine...</p>
    </div>

    <div v-else-if="regular && regular.blocks.length === 0" class="empty-state">
      <h3>The routine has not been added yet</h3>
      <p style="margin: 0">Your section CR has not added the regular routine for Section {{ appState.viewingSection }} yet.</p>
    </div>

    <template v-else-if="regular">
      <RoutineGrid
        :days="gridDays"
        :periods="regular.periods"
        :subsection="viewingSubsection"
        :show-dates="false"
      />
    </template>
  </section>
</template>

<style scoped>
.rt-toolbar {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 14px;
}

.tb-top-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.tb-info {
  min-width: 0;
}

.tb-title {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.1;
}

.tb-week {
  font-size: 13px;
  color: var(--text-muted);
  margin-top: 3px;
}

.tb-controls {
  display: flex;
  align-items: stretch;
  gap: 6px;
}

.tb-sep {
  width: 1px;
  height: 18px;
  background: var(--border-strong);
  margin: 0 2px;
}

.seg-group {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--border);
  border-radius: 6px;
  flex-shrink: 0;
}

.seg-btn {
  min-width: 38px;
  min-height: 38px;
  padding: 0 10px;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--text-muted);
  font-weight: 600;
  font-size: 13px;
  cursor: pointer;
}

.seg-btn:hover:not(.active) {
  background: var(--btn-hover);
  color: var(--text);
}

.seg-btn.active {
  background: var(--ink);
  color: var(--ink-text);
}

.week-tabs {
  flex: 1 1 0%;
  min-width: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--border);
  border-radius: 6px;
}

.w-tab {
  min-width: 0;
  min-height: 38px;
  padding: 0 8px;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--text-muted);
  font-size: 12.5px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  text-decoration: none;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.w-tab:hover:not(.active) {
  background: var(--btn-hover);
  color: var(--text);
  text-decoration: none;
}

.w-tab.active {
  background: var(--ink);
  color: var(--ink-text);
  font-weight: 600;
}

.mode-btn {
  min-width: 44px;
  min-height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  background: transparent;
  color: var(--text);
  cursor: pointer;
  flex-shrink: 0;
}

.mode-btn:hover {
  background: var(--btn-hover);
}

.desktop-print,
.desktop-flex {
  display: none;
}

.phone-print,
.phone-only {
  display: inline-flex;
}

@media (min-width: 768px) {
  .rt-toolbar {
    flex-direction: row;
    align-items: flex-end;
    justify-content: space-between;
    margin-bottom: 18px;
  }
  .tb-title {
    font-size: 28px;
  }
  .tb-controls {
    align-items: center;
  }
  .seg-group,
  .week-tabs {
    border: 0;
    padding: 0;
  }
  .seg-btn,
  .w-tab {
    min-height: 32px;
    min-width: 34px;
    font-size: 13px;
  }
  .week-tabs {
    flex: 0 0 auto;
    display: inline-flex;
  }
  .desktop-print,
  .desktop-flex {
    display: inline-flex;
  }
  .phone-print,
  .phone-only {
    display: none;
  }
}

.table-wrap {
  overflow-x: auto;
}

.ct-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}

.ct-table th,
.ct-table td {
  border: 1px solid var(--border);
  padding: 8px 10px;
  text-align: left;
  vertical-align: top;
}

.ct-table th {
  background: var(--surface-subtle);
  font-weight: 700;
}
</style>
