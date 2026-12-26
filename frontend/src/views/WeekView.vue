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
      .filter((b) => b.state !== 'cancelled' && isBlockVisibleForSubsection(b, viewingSubsection.value))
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
    <!-- Compact engineering drawing title block: batch, section, week dates, inline switcher -->
    <div class="title-block">
      <div class="tb-info">
        <div class="tb-heading-row">
          <span class="tb-kicker">BUET CE'25</span>
          <span class="tb-sub-chip">
            <template v-if="viewingSubsection !== 'both'">{{ appState.viewingSection }}{{ viewingSubsection }}</template>
            <template v-else>All</template>
          </span>
        </div>
        <h1 class="tb-title">Section {{ appState.viewingSection }} Routine</h1>
        <div class="tb-week">{{ weekLabel }}</div>
      </div>

      <!-- Desktop middle cell: explicit week block -->
      <div class="tb-week-desktop">
        <span class="tb-kicker">WEEK (SAT–WED)</span>
        <strong>{{ weekLabel }}</strong>
      </div>

      <!-- Quick section switcher (does not alter saved choice) -->
      <div class="tb-switcher quick-switcher" data-tour="section-switcher" role="group" aria-label="Switch section preview">
        <span class="tb-kicker tb-sw-label">SECTION</span>
        <div class="seg-group">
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
      </div>
    </div>

    <!-- Single-row controls: This week / Next week / Regular + mobile Day/Grid toggle -->
    <div class="controls-bar">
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
  flex: 1;
}

.tb-heading-row {
  display: flex;
  align-items: center;
  gap: 6px;
}

.tb-kicker {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.tb-sub-chip {
  font-size: 10px;
  font-weight: 700;
  padding: 0 5px;
  line-height: 1.45;
  border: 1px solid var(--border-strong);
  background: var(--surface-subtle);
  border-radius: 2px;
  color: var(--text);
}

.tb-title {
  margin: 1px 0 0;
  font-size: 17px;
  line-height: 1.2;
}

.tb-week {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tb-week-desktop {
  display: none;
}

.tb-switcher {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  flex-shrink: 0;
}

.tb-sw-label {
  display: none;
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
  transition: background-color 0.12s ease, color 0.12s ease;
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
  min-width: 0;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--btn-border);
  border-radius: var(--radius);
  background: var(--control-track);
}

.w-tab {
  min-height: 40px;
  padding: 0 4px;
  border: 0;
  border-radius: 2px;
  background: transparent;
  color: var(--text-muted);
  font-size: 12.5px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  text-decoration: none;
  white-space: nowrap;
  transition: background-color 0.12s ease, color 0.12s ease;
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
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-height: 44px;
  min-width: 66px;
  padding: 0 10px;
  border: 1px solid var(--btn-border);
  border-radius: var(--radius);
  background: var(--btn-bg);
  color: var(--text);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  flex-shrink: 0;
  box-shadow: var(--shadow-btn);
}

.mode-btn:hover {
  background: var(--btn-hover);
}

.mode-btn:active {
  transform: translateY(1px);
}

.phone-only {
  display: inline-flex;
}

div.phone-only {
  display: block;
}

.desktop-only {
  display: none;
}

.phone-inline {
  display: inline;
}

.desktop-inline {
  display: none;
}

@media (min-width: 768px) {
  .title-block {
    display: grid;
    grid-template-columns: 2fr 1.2fr auto;
    padding: 0;
    margin-bottom: 10px;
  }
  .tb-info {
    padding: 9px 14px;
    border-right: 1px solid var(--border);
  }
  .tb-title {
    font-size: 20px;
  }
  .tb-week {
    display: none;
  }
  .tb-week-desktop {
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 9px 14px;
    border-right: 1px solid var(--border);
  }
  .tb-switcher {
    padding: 8px 14px;
    align-items: flex-start;
  }
  .tb-sw-label {
    display: block;
  }
  .seg-btn {
    min-height: 34px;
    min-width: 38px;
  }
  .controls-bar {
    max-width: 420px;
  }
  .w-tab {
    font-size: 13.5px;
    padding: 0 12px;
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
  margin-top: 10px;
  padding: 8px 10px;
  border: 1px solid var(--border);
  background: var(--surface);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.legend-items {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.legend-note {
  font-size: 11.5px;
  color: var(--text-muted);
}
</style>
