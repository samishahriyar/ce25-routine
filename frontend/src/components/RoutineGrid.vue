<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { CheckCircle2, XCircle, PlusCircle, Clock, Radio, ClipboardList } from 'lucide-vue-next'
import type {
  CTMarker,
  DisplayBlockState,
  PeriodMeta,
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
  isMousePointerDevice,
} from '@/utils/time'
import CourseDetailModal from '@/components/CourseDetailModal.vue'

const props = withDefaults(
  defineProps<{
    days: WeekDayPayload[]
    periods: PeriodMeta[]
    subsection?: SubsectionChoice
    editable?: boolean
    showDates?: boolean
    nowMs?: number
    nextBlockId?: string | null
  }>(),
  {
    subsection: 'both',
    editable: false,
    showDates: false,
    nowMs: () => Date.now(),
    nextBlockId: null,
  }
)

const emit = defineEmits<{
  (e: 'addCell', weekday: number, period: number): void
  (e: 'editBlock', block: RoutineBlock): void
}>()

const scrollContainer = ref<HTMLElement | null>(null)
const clock = computed(() => getDhakaClock(props.nowMs))

// Hover/focus popover vs touch bottom sheet (via media query, NOT screen width)
const activeBlock = ref<RoutineBlock | null>(null)
const activeDisplayState = ref<DisplayBlockState>('regular')
const activeMode = ref<'popover' | 'sheet'>('sheet')
const anchorRect = ref<{ top: number; left: number; bottom: number; width: number } | null>(null)

function getBlockStatus(block: RoutineBlock) {
  if (!props.showDates || props.editable) {
    return { isPast: false, isNow: false, isNext: false, displayState: block.state as DisplayBlockState }
  }
  return computeBlockTemporalStatus(block, clock.value, props.nextBlockId)
}

function visibleBlocksForDay(day: WeekDayPayload): RoutineBlock[] {
  return (day.blocks || []).filter((b) =>
    props.editable ? true : isBlockVisibleForSubsection(b, props.subsection)
  )
}

interface CellGroup {
  start: number
  span: number
  blocks: RoutineBlock[]
  cts: CTMarker[]
}

function buildRowGroups(day: WeekDayPayload): CellGroup[] {
  const blocks = visibleBlocksForDay(day)
  const cts = day.cts || []

  // Find connected overlapping column intervals so stacked subsections / cancel+add never break alignment
  const occupied = new Array(10).fill(false)
  const blockMap = new Map<number, RoutineBlock[]>()
  for (const b of blocks) {
    const start = Math.max(1, Math.min(9, b.start_period))
    const end = Math.min(9, start + b.span - 1)
    for (let p = start; p <= end; p++) occupied[p] = true
    if (!blockMap.has(start)) blockMap.set(start, [])
    blockMap.get(start)!.push(b)
  }

  const groups: CellGroup[] = []
  let p = 1
  while (p <= 9) {
    if (!occupied[p]) {
      groups.push({
        start: p,
        span: 1,
        blocks: [],
        cts: cts.filter((ct) => ct.period === p),
      })
      p++
      continue
    }
    // Expand until no active block crosses boundary
    let groupEnd = p
    let changed = true
    while (changed) {
      changed = false
      for (const b of blocks) {
        const bs = b.start_period
        const be = Math.min(9, bs + b.span - 1)
        if (bs <= groupEnd && be >= p && be > groupEnd) {
          groupEnd = be
          changed = true
        }
      }
    }
    const groupBlocks = blocks.filter((b) => b.start_period >= p && b.start_period <= groupEnd)
    const groupCts = cts.filter((ct) => ct.period >= p && ct.period <= groupEnd)
    groups.push({
      start: p,
      span: groupEnd - p + 1,
      blocks: groupBlocks,
      cts: groupCts,
    })
    p = groupEnd + 1
  }
  return groups
}

function getBlockClasses(block: RoutineBlock) {
  const st = getBlockStatus(block)
  return {
    'block-cell': true,
    'state-now': st.displayState === 'now',
    'state-next': st.displayState === 'next',
    'state-added': block.state === 'added',
    'state-cancelled': block.state === 'cancelled',
    'state-finished': st.isPast && block.state !== 'added' && block.state !== 'cancelled',
    'state-faded': st.isPast && (block.state === 'added' || block.state === 'cancelled'),
    'state-reserved': !block.course_id,
    'is-lab': Boolean(block.course_id) && block.course_type === 'sessional',
    'block-editable': props.editable,
  }
}

function stateBadgeInfo(block: RoutineBlock): { text: string; icon: any; cls: string } | null {
  if (!props.showDates || props.editable || !block.course_id) return null
  const st = getBlockStatus(block)
  if (block.state === 'cancelled') return { text: 'Cancelled', icon: XCircle, cls: 'badge-cancelled' }
  if (st.isNow) return { text: 'Now', icon: Radio, cls: 'badge-accent' }
  if (st.isNext) return { text: 'Next', icon: Clock, cls: 'badge-accent' }
  if (block.state === 'added') return { text: 'Added', icon: PlusCircle, cls: 'badge-added' }
  if (st.isPast) return { text: 'Finished', icon: CheckCircle2, cls: 'badge-finished' }
  return null
}

function onBlockEnter(event: Event, block: RoutineBlock) {
  if (props.editable) return
  if (!isMousePointerDevice()) return
  const el = event.currentTarget as HTMLElement
  const rect = el.getBoundingClientRect()
  activeBlock.value = block
  activeDisplayState.value = getBlockStatus(block).displayState
  activeMode.value = 'popover'
  anchorRect.value = { top: rect.top, left: rect.left, bottom: rect.bottom, width: rect.width }
}

function onBlockLeave() {
  if (activeMode.value === 'popover') {
    activeBlock.value = null
  }
}

function onBlockClick(event: Event, block: RoutineBlock) {
  if (props.editable) {
    emit('editBlock', block)
    return
  }
  if (isMousePointerDevice()) {
    onBlockEnter(event, block)
  } else {
    activeBlock.value = block
    activeDisplayState.value = getBlockStatus(block).displayState
    activeMode.value = 'sheet'
  }
}

function isCurrentPeriod(p: PeriodMeta): boolean {
  if (!props.showDates) return false
  const [sh, sm] = p.start.split(':').map(Number)
  const [eh, em] = p.end.split(':').map(Number)
  const cur = clock.value.minutesOfDay
  return cur >= sh * 60 + sm && cur < eh * 60 + em
}

onMounted(() => {
  // Jump horizontal scroll to the current period on small screens
  if (!props.showDates || !scrollContainer.value) return
  const el = scrollContainer.value.querySelector('.period-head.is-current') as HTMLElement | null
  if (el) {
    scrollContainer.value.scrollLeft = Math.max(0, el.offsetLeft - 110)
  }
})
</script>

<template>
  <div ref="scrollContainer" class="grid-scroll">
    <table class="routine-grid" role="grid">
      <thead>
        <tr>
          <th class="day-col sticky-corner" scope="col">Day / Time</th>
          <th
            v-for="p in periods"
            :key="p.number"
            scope="col"
            class="period-head"
            :class="{ 'is-current': isCurrentPeriod(p) }"
          >
            <span class="p-num">P{{ p.number }}</span>
            <span class="p-time">{{ p.label }}</span>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="day in days"
          :key="day.date || day.weekday"
          :class="{ 'today-row': showDates && day.date === clock.dateStr, 'holiday-row': day.is_holiday }"
        >
          <th class="day-col sticky-day" scope="row">
            <div class="day-name">{{ day.short }}</div>
            <div v-if="showDates && day.date" class="day-date">{{ formatShortDate(day.date) }}</div>
            <div v-if="day.is_holiday" class="badge badge-cancelled" style="margin-top: 3px">Holiday</div>
          </th>

          <template v-for="group in buildRowGroups(day)" :key="`${day.weekday}-${group.start}`">
            <!-- Empty cell -->
            <td
              v-if="group.blocks.length === 0 && group.cts.length === 0"
              class="grid-cell empty-cell"
              :colspan="group.span"
            >
              <button
                v-if="editable"
                type="button"
                class="add-cell-btn"
                :aria-label="`Add class on ${day.name} period ${group.start}`"
                @click="emit('addCell', day.weekday, group.start)"
              >
                + Add
              </button>
            </td>

            <!-- Occupied cell group (preserves exact alignment for stacked subsections & multi-period sessionals) -->
            <td v-else class="grid-cell occupied-cell" :colspan="group.span">
              <div
                class="sub-grid"
                :style="{ gridTemplateColumns: `repeat(${group.span}, minmax(0, 1fr))` }"
              >
                <button
                  v-for="b in group.blocks"
                  :key="b.block_id"
                  type="button"
                  :class="getBlockClasses(b)"
                  :style="{
                    gridColumn: `${Math.max(1, b.start_period - group.start + 1)} / span ${Math.min(group.span, b.span)}`,
                  }"
                  @mouseenter="onBlockEnter($event, b)"
                  @mouseleave="onBlockLeave"
                  @focus="onBlockEnter($event, b)"
                  @blur="onBlockLeave"
                  @click="onBlockClick($event, b)"
                >
                  <div class="b-top">
                    <span class="b-code">{{ b.display_code }}</span>
                    <span v-if="b.audience !== 'all'" class="b-sub">{{ b.audience_label }}</span>
                    <span v-if="b.course_id && b.course_type === 'sessional'" class="b-sub">LAB</span>
                  </div>
                  <div v-if="editable && b.room" class="b-meta-mini">{{ b.room }}</div>
                  <div v-if="stateBadgeInfo(b)" class="b-state">
                    <span class="badge" :class="stateBadgeInfo(b)!.cls">
                      <component :is="stateBadgeInfo(b)!.icon" :size="11" />
                      {{ stateBadgeInfo(b)!.text }}
                    </span>
                  </div>
                </button>

                <!-- CT markers on their date/period -->
                <div
                  v-for="ct in group.cts"
                  :key="`ct-${ct.id}`"
                  class="ct-marker"
                  :class="{ 'ct-cancelled': ct.status === 'cancelled' }"
                  :style="{
                    gridColumn: `${Math.max(1, ct.period - group.start + 1)} / span 1`,
                  }"
                >
                  <ClipboardList :size="11" />
                  <span>{{ ct.course_code }} CT · {{ formatTime12h(ct.start_time) }}</span>
                  <span v-if="ct.status === 'cancelled'">(Cancelled)</span>
                </div>
              </div>
              <button
                v-if="editable"
                type="button"
                class="add-sub-btn"
                title="Add another block in this slot (e.g., other subsection)"
                @click="emit('addCell', day.weekday, group.start)"
              >
                +
              </button>
            </td>
          </template>
        </tr>
      </tbody>
    </table>
  </div>

  <CourseDetailModal
    :block="activeBlock"
    :display-state="activeDisplayState"
    :mode="activeMode"
    :anchor-rect="anchorRect"
    @close="activeBlock = null"
  />
</template>

<style scoped>
/* Minimal Typographic: zero outer box, zero vertical dividers, horizontal hairlines only */
.routine-grid {
  width: 100%;
  min-width: 820px;
  border-collapse: collapse;
  font-family: var(--font-grid);
  table-layout: fixed;
}

.routine-grid th,
.routine-grid td {
  border-right: 0;
  border-bottom: 1px solid var(--border);
  padding: 0;
  vertical-align: middle;
}

.routine-grid tbody tr:last-child > th,
.routine-grid tbody tr:last-child > td {
  border-bottom: 1px solid var(--border);
}

.period-head {
  position: sticky;
  top: 0;
  z-index: 5;
  background: var(--bg);
  color: var(--text-muted);
  padding: 8px 4px 12px !important;
  text-align: center;
  border-bottom: 1px solid var(--border-strong) !important;
  font-weight: 500;
}

.period-head.is-current {
  background: var(--bg);
  color: var(--accent);
}

.p-num {
  display: block;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  opacity: 0.72;
}

.p-time {
  display: block;
  font-size: 11.5px;
  font-weight: 500;
  white-space: nowrap;
}

.day-col {
  width: 74px;
  background: var(--bg);
  padding: 12px 8px 12px 0 !important;
  text-align: left;
  border-right: 0 !important;
}

.sticky-corner {
  position: sticky;
  left: 0;
  top: 0;
  z-index: 10;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.07em;
  vertical-align: middle !important;
  border-bottom: 1px solid var(--border-strong) !important;
}

.sticky-day {
  position: sticky;
  left: 0;
  z-index: 4;
  vertical-align: middle !important;
}

.day-name {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.2;
}

.day-date {
  font-size: 11.5px;
  color: var(--text-muted);
  font-weight: 400;
  margin-top: 2px;
}

.today-row > .sticky-day {
  background: var(--bg);
  color: var(--accent);
}

.grid-cell {
  min-height: 76px;
  height: 84px;
  background: transparent;
  position: relative;
}

.holiday-row .empty-cell {
  background: var(--cancelled-bg);
  opacity: 0.55;
}

.occupied-cell {
  padding: 8px 5px !important;
  background: transparent;
}

.sub-grid {
  display: grid;
  gap: 6px;
  min-height: 60px;
}

.block-cell {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: flex-start;
  gap: 4px;
  width: 100%;
  min-height: 60px;
  padding: 10px 12px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: var(--shadow-card);
  text-align: left;
  cursor: pointer;
  color: var(--text);
  font-family: var(--font-grid);
  transition: background-color 0.14s ease, border-color 0.14s ease;
}

.block-cell:hover {
  background: var(--btn-hover);
  border-color: var(--border-strong);
}

/* Sessional / Lab blocks get a calm tinted surface */
.block-cell.is-lab {
  background: var(--surface-subtle);
  border-color: var(--border-strong);
}

.b-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  width: 100%;
}

.b-code {
  font-size: 14px;
  font-weight: 600;
  letter-spacing: -0.015em;
  line-height: 1.2;
}

.b-sub {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.04em;
  padding: 1px 5px;
  border-radius: 4px;
  border: 1px solid var(--border-strong);
  background: transparent;
  color: var(--text-muted);
}

.b-meta-mini {
  font-size: 11px;
  color: var(--text-muted);
}

.b-state {
  margin-top: 1px;
}

.state-now {
  border-color: var(--accent);
  border-width: 1.5px;
  background: var(--surface);
}

.state-next {
  border-color: var(--accent);
}

.state-added {
  border-left: 3px solid var(--added);
  background: var(--surface);
}

.state-cancelled {
  border-left: 3px solid var(--cancelled);
  background: var(--surface);
}

.state-cancelled .b-code {
  text-decoration: line-through;
  color: var(--cancelled);
}

.state-finished {
  background: transparent;
  color: var(--finished);
  opacity: 0.45;
}

.state-faded {
  opacity: 0.48;
}

/* Ordinary labels (e.g. Reserved for CT): quiet italic note, no noisy box */
.state-reserved {
  background: transparent;
  border: 0;
  box-shadow: none;
  padding-left: 4px;
  color: var(--text-muted);
  font-style: italic;
}

.state-reserved:hover {
  background: var(--btn-hover);
  border: 0;
}

.state-reserved .b-code {
  font-size: 12.5px;
  font-weight: 400;
}

.state-reserved.block-editable {
  border: 1px dashed var(--border-strong);
  padding-left: 10px;
}

.ct-marker {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 6px;
  font-size: 10.5px;
  font-weight: 600;
  background: transparent;
  border: 1px solid var(--border-strong);
  color: var(--text);
  border-radius: 4px;
}

.ct-cancelled {
  border-color: var(--cancelled);
  color: var(--cancelled);
  text-decoration: line-through;
}

.add-cell-btn {
  width: 100%;
  height: 100%;
  min-height: 68px;
  border: 1px dashed transparent;
  border-radius: 6px;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  font-family: var(--font-sans);
  font-size: 12px;
}

.add-cell-btn:hover {
  border-color: var(--border-strong);
  background: var(--btn-hover);
  color: var(--text);
}

.add-sub-btn {
  position: absolute;
  right: 4px;
  bottom: 4px;
  min-width: 24px;
  min-height: 24px;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--text-muted);
  border-radius: 5px;
  font-size: 13px;
  line-height: 1;
  cursor: pointer;
  padding: 0;
}

.add-sub-btn:hover {
  color: var(--text);
  border-color: var(--ink);
}
</style>
