<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { Calendar, Clock, MapPin, ClipboardList } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { CTRecord, PaginatedResponse } from '@/types'
import { appState, startCountdownTicker } from '@/stores/app'
import { computeCtCountdown, formatShortDate, formatTime12h } from '@/utils/time'

const scope = ref<'upcoming' | 'past'>('upcoming')
const showAllSections = ref(false)
const pastCts = ref<CTRecord[]>([])
const loadingPast = ref(false)
const tickNow = ref(Date.now())
let stopTicker: (() => void) | null = null

const filteredUpcoming = computed(() => {
  const list = appState.upcomingCts || []
  if (showAllSections.value) return list
  return list.filter((ct) => ct.sections.includes(appState.savedSection))
})

const filteredPast = computed(() => {
  if (showAllSections.value) return pastCts.value
  return pastCts.value.filter((ct) => ct.sections.includes(appState.savedSection))
})

async function loadPast() {
  loadingPast.value = true
  try {
    const res = await apiFetch<PaginatedResponse<CTRecord>>('/cts/?scope=past&page_size=50')
    pastCts.value = res.data?.results || []
  } catch {
    pastCts.value = []
  } finally {
    loadingPast.value = false
  }
}

function switchScope(next: 'upcoming' | 'past') {
  scope.value = next
  if (next === 'past' && pastCts.value.length === 0) {
    loadPast()
  }
}

function countdownFor(ct: CTRecord) {
  return computeCtCountdown(ct.start_iso, ct.status, tickNow.value)
}

onMounted(() => {
  stopTicker = startCountdownTicker(() => {
    tickNow.value = Date.now()
  })
})

onUnmounted(() => {
  stopTicker?.()
})
</script>

<template>
  <section>
    <div class="header-bar">
      <div>
        <span class="tb-kicker">CLASS TESTS</span>
        <h1 style="margin: 2px 0 0; font-size: 20px">CT Tracker</h1>
      </div>
      <label class="row-wrap toggle-all">
        <input v-model="showAllSections" type="checkbox" />
        <span>Show all sections</span>
      </label>
    </div>

    <div class="tabs-bar" role="tablist">
      <button
        type="button"
        role="tab"
        :aria-selected="scope === 'upcoming'"
        class="tab-btn"
        :class="{ active: scope === 'upcoming' }"
        @click="switchScope('upcoming')"
      >
        Upcoming ({{ filteredUpcoming.length }})
      </button>
      <button
        type="button"
        role="tab"
        :aria-selected="scope === 'past'"
        class="tab-btn"
        :class="{ active: scope === 'past' }"
        @click="switchScope('past')"
      >
        Past
      </button>
    </div>

    <template v-if="scope === 'upcoming'">
      <div v-if="filteredUpcoming.length === 0" class="empty-state">
        <h3>No upcoming CTs</h3>
        <p style="margin: 0">
          {{ showAllSections ? 'No upcoming CTs have been posted for any section.' : `No upcoming CTs posted for Section ${appState.savedSection}.` }}
        </p>
      </div>

      <div v-else class="ct-list">
        <article
          v-for="ct in filteredUpcoming"
          :key="ct.id"
          class="sheet-card ct-item"
          :class="{ 'ct-item-cancelled': ct.status === 'cancelled' }"
        >
          <div class="row-wrap" style="justify-content: space-between; align-items: flex-start">
            <div>
              <strong class="ct-code">{{ ct.course_code }}</strong>
              <span v-if="ct.course_title" class="muted" style="margin-left: 8px; font-size: 13.5px">
                {{ ct.course_title }}
              </span>
            </div>
            <div class="row-wrap">
              <span v-for="s in ct.sections" :key="s" class="badge">Sec {{ s }}</span>
              <span v-if="ct.status === 'cancelled'" class="badge badge-cancelled">Cancelled</span>
            </div>
          </div>

          <div v-if="countdownFor(ct).show" class="countdown-box" role="timer" aria-live="off">
            <Clock :size="15" />
            <span>Starts in <strong>{{ countdownFor(ct).label }}</strong></span>
          </div>

          <div class="ct-meta-row">
            <span><Calendar :size="14" /> {{ ct.day_name }}, {{ formatShortDate(ct.date) }}</span>
            <span><Clock :size="14" /> {{ formatTime12h(ct.start_time, true) }}<template v-if="ct.duration_minutes"> ({{ ct.duration_minutes }} min)</template></span>
            <span><MapPin :size="14" /> {{ ct.room || 'Room TBA' }}</span>
          </div>

          <div v-if="ct.syllabus" class="ct-syllabus">
            <ClipboardList :size="14" />
            <span><strong>Syllabus:</strong> {{ ct.syllabus }}</span>
          </div>
          <p v-if="ct.note" class="muted" style="margin: 6px 0 0; font-size: 13px">Note: {{ ct.note }}</p>
        </article>
      </div>
    </template>

    <template v-else>
      <div v-if="loadingPast" class="empty-state"><p style="margin: 0">Loading past CTs...</p></div>
      <div v-else-if="filteredPast.length === 0" class="empty-state">
        <h3>No past CTs yet</h3>
        <p style="margin: 0">Finished CTs will appear here automatically.</p>
      </div>
      <div v-else class="ct-list">
        <article v-for="ct in filteredPast" :key="ct.id" class="sheet-card ct-item ct-item-past">
          <div class="row-wrap" style="justify-content: space-between">
            <strong>{{ ct.course_code }}</strong>
            <div class="row-wrap">
              <span v-for="s in ct.sections" :key="s" class="badge">Sec {{ s }}</span>
              <span class="badge" :class="ct.status === 'cancelled' ? 'badge-cancelled' : 'badge-finished'">
                {{ ct.status === 'cancelled' ? 'Cancelled' : 'Finished' }}
              </span>
            </div>
          </div>
          <div class="ct-meta-row">
            <span>{{ ct.day_name }}, {{ formatShortDate(ct.date) }}</span>
            <span>{{ formatTime12h(ct.start_time, true) }}</span>
            <span v-if="ct.room">Room {{ ct.room }}</span>
          </div>
          <div v-if="ct.syllabus" class="muted" style="font-size: 13px; margin-top: 4px">{{ ct.syllabus }}</div>
        </article>
      </div>
    </template>
  </section>
</template>

<style scoped>
.header-bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  padding: 10px 12px;
  margin-bottom: 10px;
}

.tb-kicker {
  display: block;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.toggle-all {
  font-size: 13.5px;
  cursor: pointer;
  min-height: 44px;
}

.ct-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ct-item {
  border-left: 3px solid var(--accent);
}

.ct-item-cancelled {
  border-left-color: var(--cancelled);
  background: var(--cancelled-bg);
}

.ct-item-cancelled .ct-code {
  text-decoration: line-through;
  color: var(--cancelled);
}

.ct-item-past {
  border-left-color: var(--finished);
  opacity: 0.8;
}

.ct-code {
  font-family: var(--font-grid);
  font-size: 18px;
}

.countdown-box {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  padding: 5px 10px;
  background: var(--accent-bg);
  border: 1px solid var(--accent);
  color: var(--accent);
  border-radius: var(--radius);
  font-variant-numeric: tabular-nums;
  font-size: 13.5px;
}

.ct-meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 8px;
  font-size: 13.5px;
  color: var(--text-muted);
}

.ct-meta-row span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.ct-syllabus {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--border);
  font-size: 13.5px;
  white-space: pre-wrap;
}
</style>
