<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { LayoutGrid, List, RefreshCw } from 'lucide-vue-next'
import type { SectionCode, WeekRoutineResponse } from '@/types'
import {
  appState,
  dhakaClock,
  switchViewingSection,
  syncAllForViewingSection,
} from '@/stores/app'
import {
  formatWeekRange,
  isBlockVisibleForSubsection,
  timeToMinutes,
} from '@/utils/time'
import RoutineGrid from '@/components/RoutineGrid.vue'
import DayTimeline from '@/components/DayTimeline.vue'

const activeWeek = ref<'this' | 'next'>('this')
const phoneViewMode = ref<'timeline' | 'grid'>('timeline')

const currentWeekData = computed<WeekRoutineResponse | null>(() =>
  activeWeek.value === 'this' ? appState.thisWeek : appState.nextWeek
)

const weekLabel = computed(() => {
  const wk = currentWeekData.value
  if (!wk) return 'Loading dates...'
  return formatWeekRange(wk.week_start, wk.week_end)
})

const viewingSubsection = computed(() =>
  appState.viewingSection === appState.savedSection ? appState.savedSubsection : 'both'
)

// Determine the single "Next" non-cancelled upcoming block in the active week
const nextBlockId = computed<string | null>(() => {
  const wk = currentWeekData.value
  if (!wk) return null
  const clk = dhakaClock.value
  for (const day of wk.days) {
    if (day.date < clk.dateStr) continue
    const candidates = day.blocks
      .filter((b) => Boolean(b.course_id) && b.state !== 'cancelled' && isBlockVisibleForSubsection(b, viewingSubsection.value))
      .sort((a, b) => timeToMinutes(a.start_time) - timeToMinutes(b.start_time))
    for (const b of candidates) {
      const startMin = timeToMinutes(b.start_time)
      if (day.date > clk.dateStr || startMin > clk.minutesOfDay) {
        return b.block_id
      }
    }
  }
  return null
})
</script>

<template>
  <section class="routine-page">
    <!-- Minimal borderless editorial toolbar (single DOM, responsive CSS grid) -->
    <header class="rt-toolbar">
      <div class="tb-info">
        <div class="tb-heading-row">
          <h1 class="tb-title">Section {{ appState.viewingSection }}</h1>
          <span v-if="viewingSubsection !== 'both'" class="tb-sub-chip">{{ appState.viewingSection }}{{ viewingSubsection }}</span>
        </div>
        <div class="tb-week">{{ weekLabel }}</div>
      </div>

      <div class="seg-group quick-switcher" data-tour="section-switcher" role="group" aria-label="Switch section preview">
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

      <span class="tb-sep desktop-inline" aria-hidden="true"></span>

      <div class="tb-controls">
        <div class="week-tabs" data-tour="week-tabs" role="tablist" aria-label="Routine view">
          <button
            type="button"
            role="tab"
            :aria-selected="activeWeek === 'this'"
            class="w-tab"
            :class="{ active: activeWeek === 'this' }"
            @click="activeWeek = 'this'"
          >
            This week
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="activeWeek === 'next'"
            class="w-tab"
            :class="{ active: activeWeek === 'next' }"
            @click="activeWeek = 'next'"
          >
            Next week
          </button>
          <RouterLink to="/regular" class="w-tab">
            Regular
          </RouterLink>
        </div>

        <button
          type="button"
          class="mode-btn phone-only"
          data-tour="mode-toggle"
          :aria-label="phoneViewMode === 'timeline' ? 'Switch to full week grid' : 'Switch to day view'"
          @click="phoneViewMode = phoneViewMode === 'timeline' ? 'grid' : 'timeline'"
        >
          <LayoutGrid v-if="phoneViewMode === 'timeline'" :size="15" />
          <List v-else :size="15" />
          <span>{{ phoneViewMode === 'timeline' ? 'Grid' : 'Day' }}</span>
        </button>
      </div>
    </header>

    <div v-if="appState.viewingSection !== appState.savedSection" class="banner banner-accent">
      <span>Previewing Section {{ appState.viewingSection }}. Your saved section is still {{ appState.savedSection }}.</span>
      <button type="button" class="sheet-btn sheet-btn-sm" @click="switchViewingSection(appState.savedSection)">
        Back to {{ appState.savedSection }}
      </button>
    </div>

    <div v-if="appState.syncError && !currentWeekData" class="banner banner-error">
      <span>{{ appState.syncError }}</span>
      <button type="button" class="sheet-btn sheet-btn-sm" @click="syncAllForViewingSection(true)">
        <RefreshCw :size="14" /> Retry
      </button>
    </div>

    <div v-else-if="!currentWeekData && appState.syncing" class="empty-state">
      <p style="margin: 0">Loading routine...</p>
    </div>

    <div v-else-if="currentWeekData && !currentWeekData.has_any_regular_slots && currentWeekData.days.every(d => d.blocks.length === 0)" class="empty-state">
      <h3>The routine has not been added yet</h3>
      <p style="margin: 0">Your section CR has not entered classes for Section {{ appState.viewingSection }} yet.</p>
    </div>

    <template v-else-if="currentWeekData">
      <!-- Phone: Day timeline default, toggleable to sideways-scrolling week grid -->
      <div class="phone-only" data-tour="routine-area">
        <DayTimeline
          v-if="phoneViewMode === 'timeline'"
          :days="currentWeekData.days"
          :subsection="viewingSubsection"
          :show-dates="true"
          :now-ms="appState.nowMs"
          :next-block-id="nextBlockId"
        />
        <RoutineGrid
          v-else
          :days="currentWeekData.days"
          :periods="currentWeekData.periods"
          :subsection="viewingSubsection"
          :show-dates="true"
          :now-ms="appState.nowMs"
          :next-block-id="nextBlockId"
        />
      </div>

      <!-- Tablet & Desktop: full 5x9 grid -->
      <div class="desktop-only" data-tour="routine-area">
        <RoutineGrid
          :days="currentWeekData.days"
          :periods="currentWeekData.periods"
          :subsection="viewingSubsection"
          :show-dates="true"
          :now-ms="appState.nowMs"
          :next-block-id="nextBlockId"
        />
      </div>

      <!-- Compact legend -->
      <div class="legend" data-tour="legend" aria-label="Block state legend">
        <div class="legend-items">
          <span class="badge">Regular</span>
          <span class="badge badge-accent">Now / Next</span>
          <span class="badge badge-added">Added</span>
          <span class="badge badge-cancelled">Cancelled</span>
          <span class="badge badge-finished">Finished</span>
        </div>
        <span class="legend-note">
          Asia/Dhaka · <span class="phone-inline">Tap</span><span class="desktop-inline">Hover or tap</span> a block for details
        </span>
      </div>
    </template>
  </section>
</template>

<style scoped>
.rt-toolbar {
  display: grid;
  grid-template-columns: 1fr auto;
  grid-template-areas:
    'info sec'
    'ctrl ctrl';
  align-items: center;
  gap: 10px 10px;
  margin-bottom: 14px;
}

.tb-info {
  grid-area: info;
  min-width: 0;
}

.quick-switcher {
  grid-area: sec;
}

.tb-sep {
  grid-area: sep;
  width: 1px;
  height: 18px;
  background: var(--border-strong);
  margin: 0 2px;
}

.tb-controls {
  grid-area: ctrl;
  display: flex;
  align-items: stretch;
  gap: 6px;
  min-width: 0;
}

.tb-heading-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.tb-title {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.1;
}

.tb-sub-chip {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 6px;
  border: 1px solid var(--border-strong);
  border-radius: 4px;
  color: var(--text-muted);
}

.tb-week {
  font-size: 13px;
  color: var(--text-muted);
  margin-top: 3px;
}

.seg-group {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: transparent;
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
  transition: background-color 0.14s ease, color 0.14s ease;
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
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: transparent;
  overflow: hidden;
}

.w-tab {
  min-width: 0;
  min-height: 38px;
  padding: 0 6px;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--text-muted);
  font-size: 12px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  text-decoration: none;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  transition: background-color 0.14s ease, color 0.14s ease;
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
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-height: 44px;
  min-width: 64px;
  padding: 0 10px;
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  background: transparent;
  color: var(--text);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  flex-shrink: 0;
}

.mode-btn:hover {
  background: var(--btn-hover);
}

.phone-only {
  display: inline-flex;
}

div.phone-only {
  display: block;
}

.desktop-only,
.desktop-flex {
  display: none;
}

.phone-inline {
  display: inline;
}

.desktop-inline {
  display: none;
}

@media (min-width: 768px) {
  .rt-toolbar {
    display: flex;
    flex-direction: row;
    align-items: flex-end;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 18px;
  }
  .tb-info {
    margin-right: auto;
  }
  .tb-title {
    font-size: 28px;
  }
  .tb-controls {
    align-items: center;
    flex-wrap: nowrap;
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
    padding: 0 10px;
  }
  .week-tabs {
    flex: 0 0 auto;
    display: inline-flex;
    overflow: visible;
  }
  .phone-only,
  div.phone-only {
    display: none;
  }
  .desktop-only {
    display: block;
  }
  .phone-inline {
    display: none;
  }
  .desktop-inline {
    display: inline;
  }
}

.legend {
  margin-top: 14px;
  padding: 6px 0 0;
  border: 0;
  background: transparent;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.legend-items {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.legend-note {
  font-size: 12px;
  color: var(--text-muted);
}
</style>
