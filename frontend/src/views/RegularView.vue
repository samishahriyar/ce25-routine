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
    <div class="title-block">
      <div class="tb-info">
        <span class="tb-kicker">BUET CE'25 · REGULAR</span>
        <h1 class="tb-title">Section {{ appState.viewingSection }} Routine</h1>
      </div>
      <div class="tb-actions no-print">
        <div class="seg-group" role="group" aria-label="Switch section preview">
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
        <button type="button" class="sheet-btn sheet-btn-sm desktop-print" @click="printSheet">
          <Printer :size="15" /> Print A4
        </button>
      </div>
    </div>

    <div class="controls-bar no-print">
      <div class="week-tabs" role="tablist" aria-label="Routine view">
        <RouterLink to="/" class="w-tab">This / Next week</RouterLink>
        <span class="w-tab active">Regular</span>
      </div>
      <button type="button" class="mode-btn phone-print" aria-label="Print A4 landscape" @click="printSheet">
        <Printer :size="15" />
      </button>
    </div>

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
.title-block {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  background: var(--surface);
  padding: 8px 10px;
  margin-bottom: 8px;
  box-shadow: var(--shadow-card);
}

.tb-info {
  min-width: 0;
}

.tb-kicker {
  display: block;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.tb-title {
  margin: 1px 0 0;
  font-size: 17px;
  line-height: 1.2;
}

.tb-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.seg-group {
  display: inline-grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--btn-border);
  border-radius: var(--radius);
  background: var(--control-track);
}

.seg-btn {
  min-width: 38px;
  min-height: 40px;
  padding: 0 10px;
  border: 0;
  border-radius: 2px;
  background: transparent;
  color: var(--text-muted);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
}

.seg-btn:hover:not(.active) {
  background: var(--btn-bg);
  color: var(--text);
}

.seg-btn.active {
  background: var(--accent);
  color: var(--accent-text);
  box-shadow: var(--shadow-card);
}

.controls-bar {
  display: flex;
  align-items: stretch;
  gap: 6px;
  margin-bottom: 10px;
}

.week-tabs {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--btn-border);
  border-radius: var(--radius);
  background: var(--control-track);
}

.w-tab {
  min-height: 40px;
  padding: 0 8px;
  border: 0;
  border-radius: 2px;
  background: transparent;
  color: var(--text-muted);
  font-size: 13px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  text-decoration: none;
  white-space: nowrap;
}

.w-tab:hover:not(.active) {
  background: var(--btn-bg);
  color: var(--text);
  text-decoration: none;
}

.w-tab.active {
  background: var(--surface);
  color: var(--accent);
  font-weight: 700;
  box-shadow: var(--shadow-card);
}

.mode-btn {
  min-width: 44px;
  min-height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--btn-border);
  border-radius: var(--radius);
  background: var(--btn-bg);
  color: var(--text);
  cursor: pointer;
  box-shadow: var(--shadow-btn);
}

.mode-btn:hover {
  background: var(--btn-hover);
}

.desktop-print {
  display: none;
}

.phone-print {
  display: inline-flex;
}

@media (min-width: 768px) {
  .title-block {
    padding: 10px 14px;
    margin-bottom: 10px;
  }
  .tb-title {
    font-size: 20px;
  }
  .seg-btn {
    min-height: 36px;
  }
  .controls-bar {
    max-width: 320px;
  }
  .desktop-print {
    display: inline-flex;
  }
  .phone-print {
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
