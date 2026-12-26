<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { CheckCircle2, XCircle, PlusCircle, Clock, Radio, ClipboardList, MapPin } from 'lucide-vue-next'
import type {
  DisplayBlockState,
  RoutineBlock,
  SubsectionChoice,
  WeekDayPayload,
} from '@/types'
import {
  computeBlockTemporalStatus,
  formatShortDate,
  formatTime12h,
  getDhakaClock,
  isBlockVisibleForSubsection,
} from '@/utils/time'
import CourseDetailModal from '@/components/CourseDetailModal.vue'

const props = withDefaults(
  defineProps<{
    days: WeekDayPayload[]
    subsection: SubsectionChoice
    showDates?: boolean
    nowMs?: number
    nextBlockId?: string | null
  }>(),
  {
    showDates: true,
    nowMs: () => Date.now(),
    nextBlockId: null,
  }
)

const clock = computed(() => getDhakaClock(props.nowMs))

function pickInitialDayIndex(): number {
  if (props.showDates) {
    const todayIdx = props.days.findIndex((d) => d.date === clock.value.dateStr)
    if (todayIdx !== -1) return todayIdx
    const futureIdx = props.days.findIndex((d) => d.date > clock.value.dateStr)
    if (futureIdx !== -1) return futureIdx
  } else if (clock.value.gridWeekday !== null) {
    return clock.value.gridWeekday
  }
  return 0
}

const activeIdx = ref(pickInitialDayIndex())
watch(() => props.days.map((d) => d.date).join(','), () => {
  activeIdx.value = pickInitialDayIndex()
})

const currentDay = computed(() => props.days[activeIdx.value] || props.days[0] || null)
const dayBlocks = computed(() =>
  (currentDay.value?.blocks || []).filter((b) => isBlockVisibleForSubsection(b, props.subsection))
)

const selectedBlock = ref<RoutineBlock | null>(null)
const selectedDisplayState = ref<DisplayBlockState>('unchanged')

function statusOf(block: RoutineBlock) {
  if (!props.showDates) {
    return { isPast: false, isNow: false, isNext: false, displayState: block.state as DisplayBlockState }
  }
  return computeBlockTemporalStatus(block, clock.value, props.nextBlockId)
}

function badgeOf(block: RoutineBlock) {
  if (!props.showDates || !block.course_id) return null
  const st = statusOf(block)
  if (block.state === 'cancelled') return { text: 'Cancelled', icon: XCircle, cls: 'badge-cancelled' }
  if (st.isNow) return { text: 'Now', icon: Radio, cls: 'badge-accent' }
  if (st.isNext) return { text: 'Next', icon: Clock, cls: 'badge-accent' }
  if (block.state === 'added') return { text: 'Added', icon: PlusCircle, cls: 'badge-added' }
  if (st.isPast) return { text: 'Finished', icon: CheckCircle2, cls: 'badge-finished' }
  return null
}

function openDetails(block: RoutineBlock) {
  selectedBlock.value = block
  selectedDisplayState.value = statusOf(block).displayState
}

// Swipe left/right between days on phones
let touchStartX = 0
let touchStartY = 0
function onTouchStart(e: TouchEvent) {
  touchStartX = e.touches[0].clientX
  touchStartY = e.touches[0].clientY
}
function onTouchEnd(e: TouchEvent) {
  const dx = e.changedTouches[0].clientX - touchStartX
  const dy = e.changedTouches[0].clientY - touchStartY
  if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.4) {
    if (dx < 0 && activeIdx.value < props.days.length - 1) activeIdx.value++
    else if (dx > 0 && activeIdx.value > 0) activeIdx.value--
  }
}
</script>

<template>
  <div v-if="currentDay" class="day-timeline">
    <div class="day-tabs" role="tablist" aria-label="Choose day">
      <button
        v-for="(d, idx) in days"
        :key="d.date || d.weekday"
        type="button"
        role="tab"
        :aria-selected="idx === activeIdx"
        class="day-tab"
        :class="{ active: idx === activeIdx, today: showDates && d.date === clock.dateStr }"
        @click="activeIdx = idx"
      >
        <span class="dt-short">{{ d.short }}</span>
        <span v-if="showDates && d.date" class="dt-date">{{ formatShortDate(d.date).split(' ')[0] }}</span>
      </button>
    </div>

    <div class="timeline-body" @touchstart.passive="onTouchStart" @touchend.passive="onTouchEnd">
      <div class="day-heading">
        <div>
          <strong>{{ currentDay.name }}</strong>
          <span v-if="showDates && currentDay.date" class="muted" style="margin-left: 6px; font-size: 13px">
            {{ formatShortDate(currentDay.date) }}
          </span>
        </div>
        <span class="muted" style="font-size: 12px">
          {{ dayBlocks.length }} {{ dayBlocks.length === 1 ? 'class' : 'classes' }}
        </span>
      </div>

      <div v-if="currentDay.is_holiday" class="banner banner-error">
        <span>Day cancelled: {{ currentDay.holiday_note || 'Holiday' }}</span>
      </div>

      <!-- CTs scheduled for this day -->
      <div
        v-for="ct in currentDay.cts"
        :key="`ct-${ct.id}`"
        class="ct-card"
        :class="{ 'ct-cancelled': ct.status === 'cancelled' }"
      >
        <div class="row-wrap" style="justify-content: space-between">
          <span class="row-wrap" style="font-weight: 700">
            <ClipboardList :size="15" /> {{ ct.course_code }} — CT
          </span>
          <span class="badge" :class="ct.status === 'cancelled' ? 'badge-cancelled' : 'badge-accent'">
            {{ ct.status === 'cancelled' ? 'Cancelled' : 'CT' }}
          </span>
        </div>
        <div class="muted" style="font-size: 13px; margin-top: 4px">
          {{ formatTime12h(ct.start_time, true) }}
          <span v-if="ct.room"> · Room {{ ct.room }}</span>
        </div>
      </div>

      <div v-if="dayBlocks.length === 0" class="empty-state" style="padding: 24px 12px">
        <p style="margin: 0">No classes scheduled for this day.</p>
      </div>

      <button
        v-for="b in dayBlocks"
        :key="b.block_id"
        type="button"
        class="tl-card"
        :class="{
          'tl-lab': Boolean(b.course_id) && b.course_type === 'sessional',
          'tl-label': !b.course_id,
          'tl-now': statusOf(b).displayState === 'now',
          'tl-next': statusOf(b).displayState === 'next',
          'tl-added': b.state === 'added',
          'tl-cancelled': b.state === 'cancelled',
          'tl-finished': statusOf(b).isPast && b.state !== 'added' && b.state !== 'cancelled',
          'tl-faded': statusOf(b).isPast && (b.state === 'added' || b.state === 'cancelled'),
        }"
        @click="openDetails(b)"
      >
        <div class="tl-time">
          <span>{{ formatTime12h(b.start_time) }}</span>
          <span class="muted" style="font-size: 11px">{{ formatTime12h(b.end_time) }}</span>
        </div>
        <div class="tl-main">
          <div class="tl-top">
            <strong class="tl-code">{{ b.display_code }}</strong>
            <span v-if="b.audience !== 'all'" class="badge">{{ b.audience_label }}</span>
            <span v-if="b.course_id && b.course_type === 'sessional'" class="badge">LAB</span>
            <span v-if="badgeOf(b)" class="badge" :class="badgeOf(b)!.cls">
              <component :is="badgeOf(b)!.icon" :size="11" /> {{ badgeOf(b)!.text }}
            </span>
          </div>
          <div class="tl-meta">
            <span v-if="b.course_id" class="tl-room">
              <MapPin :size="12" class="tl-pin" />
              <span>{{ b.room || 'Room TBA' }}</span>
            </span>
            <span v-else>Ordinary label (not a class)</span>
            <span v-if="b.note" class="tl-note">{{ b.note }}</span>
          </div>
        </div>
      </button>
    </div>

    <CourseDetailModal
      :block="selectedBlock"
      :display-state="selectedDisplayState"
      mode="sheet"
      @close="selectedBlock = null"
    />
  </div>
</template>

<style scoped>
.day-tabs {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 4px;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 10px;
}

.day-tab {
  min-height: 46px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: transparent;
  border: 0;
  border-radius: 6px;
  cursor: pointer;
  color: var(--text-muted);
  font-weight: 500;
  padding: 2px;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.day-tab:hover:not(.active) {
  background: var(--btn-hover);
  color: var(--text);
}

.day-tab.today {
  text-decoration: underline;
  text-decoration-color: var(--accent);
  text-underline-offset: 4px;
}

.day-tab.active {
  background: var(--ink);
  color: var(--ink-text);
  font-weight: 600;
}

.dt-short {
  font-size: 12.5px;
}

.dt-date {
  font-size: 10.5px;
  opacity: 0.78;
}

.day-heading {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: 2px 2px 6px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 2px;
  font-size: 14px;
}

.timeline-body {
  display: flex;
  flex-direction: column;
  gap: 0;
}

.tl-card {
  width: 100%;
  min-height: 62px;
  display: grid;
  grid-template-columns: 54px 1fr;
  gap: 12px;
  align-items: center;
  text-align: left;
  padding: 12px 6px;
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--border);
  border-radius: 0;
  box-shadow: none;
  cursor: pointer;
  color: var(--text);
  transition: background-color 0.14s ease;
}

.tl-card:hover {
  background: var(--btn-hover);
}

.tl-lab {
  background: var(--surface-subtle);
  padding-inline: 10px;
  border-radius: 8px;
  margin-block: 4px;
  border-bottom-color: transparent;
}

.tl-label {
  color: var(--text-muted);
  font-style: italic;
}

.tl-label .tl-code {
  font-size: 13.5px;
  font-weight: 400;
}

.tl-time {
  display: flex;
  flex-direction: column;
  font-family: var(--font-grid);
  font-weight: 600;
  font-size: 13px;
  line-height: 1.3;
}

.tl-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.tl-code {
  font-family: var(--font-grid);
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.015em;
}

.tl-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-muted);
}

.tl-room {
  display: inline-flex;
  align-items: flex-start;
  gap: 5px;
  min-width: 0;
  line-height: 1.35;
}

.tl-pin {
  flex-shrink: 0;
  margin-top: 2px;
}

.tl-note {
  color: var(--text);
  font-weight: 500;
}

.tl-now {
  border-left: 3px solid var(--accent);
  padding-left: 10px;
}

.tl-next {
  border-left: 3px solid var(--accent);
  padding-left: 10px;
}

.tl-added {
  border-left: 3px solid var(--added);
  padding-left: 10px;
}

.tl-cancelled {
  border-left: 3px solid var(--cancelled);
  padding-left: 10px;
}

.tl-cancelled .tl-code {
  text-decoration: line-through;
  color: var(--cancelled);
}

.tl-finished {
  color: var(--finished);
  opacity: 0.45;
}

.tl-faded {
  opacity: 0.48;
}

.ct-card {
  padding: 10px 12px;
  margin-block: 6px;
  background: var(--surface-subtle);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
}

.ct-cancelled {
  border-color: var(--cancelled);
  color: var(--cancelled);
  text-decoration: line-through;
}
</style>
