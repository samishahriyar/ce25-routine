<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { X, Clock, MapPin, Info } from 'lucide-vue-next'
import type { DisplayBlockState, RoutineBlock } from '@/types'
import { formatTime12h } from '@/utils/time'

const POPOVER_GAP = 6
const VIEWPORT_MARGIN = 12
const POPOVER_MAX_WIDTH = 300

const props = defineProps<{
  block: RoutineBlock | null
  displayState?: DisplayBlockState
  mode: 'sheet' | 'popover'
  anchorRect?: { top: number; left: number; bottom: number; width: number } | null
}>()

const emit = defineEmits<{ (e: 'close'): void }>()

const popoverEl = ref<HTMLElement | null>(null)
const measuredSize = ref<{ width: number; height: number } | null>(null)

function syncPopoverSize() {
  if (!popoverEl.value || props.mode !== 'popover' || !props.block) {
    measuredSize.value = null
    return
  }
  const rect = popoverEl.value.getBoundingClientRect()
  measuredSize.value = { width: rect.width, height: rect.height }
}

watch(
  () => [
    props.block?.block_id,
    props.block?.course_title,
    props.block?.room,
    props.block?.note,
    props.displayState,
    props.mode,
    props.anchorRect?.top,
    props.anchorRect?.left,
    props.anchorRect?.bottom,
  ],
  syncPopoverSize,
  { flush: 'post', immediate: true }
)

const popoverStyle = computed(() => {
  if (props.mode !== 'popover' || !props.anchorRect) return {}
  const vw = typeof window !== 'undefined' ? window.innerWidth : 1200
  const vh = typeof window !== 'undefined' ? window.innerHeight : 800
  const width = Math.min(POPOVER_MAX_WIDTH, Math.max(200, vw - VIEWPORT_MARGIN * 2))

  let left = props.anchorRect.left
  if (left + width > vw - VIEWPORT_MARGIN) {
    left = Math.max(VIEWPORT_MARGIN, vw - width - VIEWPORT_MARGIN)
  }
  left = Math.max(VIEWPORT_MARGIN, left)

  const height = measuredSize.value?.height
  if (height === undefined) {
    return {
      top: `${props.anchorRect.bottom + POPOVER_GAP}px`,
      left: `${left}px`,
      width: `${width}px`,
      visibility: 'hidden' as const,
    }
  }

  const belowTop = props.anchorRect.bottom + POPOVER_GAP
  const spaceBelow = vh - VIEWPORT_MARGIN - belowTop
  const aboveBottom = props.anchorRect.top - POPOVER_GAP
  const spaceAbove = aboveBottom - VIEWPORT_MARGIN

  let top: number
  if (height <= spaceBelow || spaceBelow >= spaceAbove) {
    top = belowTop
  } else {
    top = aboveBottom - height
  }
  top = Math.max(VIEWPORT_MARGIN, Math.min(top, Math.max(VIEWPORT_MARGIN, vh - height - VIEWPORT_MARGIN)))

  return {
    top: `${top}px`,
    left: `${left}px`,
    width: `${width}px`,
    visibility: 'visible' as const,
  }
})

const stateLabel = computed(() => {
  const s = props.displayState || props.block?.state
  if (s === 'now') return 'Now'
  if (s === 'next') return 'Next'
  if (s === 'added') return 'Added'
  if (s === 'cancelled') return 'Cancelled'
  if (s === 'finished') return 'Finished'
  return ''
})
</script>

<template>
  <!-- Hover/focus popover for mouse/pointer-fine devices -->
  <div
    v-if="block && mode === 'popover'"
    ref="popoverEl"
    class="detail-popover"
    :style="popoverStyle"
    role="tooltip"
  >
    <div class="detail-head">
      <div>
        <strong class="detail-code">{{ block.display_code }}</strong>
        <span class="badge" style="margin-left: 6px">{{ block.audience_label }}</span>
      </div>
      <span v-if="stateLabel" class="badge" :class="`badge-${displayState === 'now' || displayState === 'next' ? 'accent' : displayState}`">
        {{ stateLabel }}
      </span>
    </div>
    <p class="detail-title">
      {{ block.course_id ? (block.course_title || 'Not added yet') : (block.label || 'Reserved block') }}
    </p>
    <ul class="detail-list">
      <li><Clock :size="14" /> {{ formatTime12h(block.start_time, true) }} – {{ formatTime12h(block.end_time, true) }}</li>
      <li><MapPin :size="14" /> Room: {{ block.room || 'Not added yet' }}</li>
      <li v-if="block.note" class="detail-note"><Info :size="14" /> {{ block.note }}</li>
    </ul>
  </div>

  <!-- Bottom sheet for touch devices -->
  <div
    v-else-if="block && mode === 'sheet'"
    class="sheet-backdrop"
    role="dialog"
    aria-modal="true"
    :aria-label="`Details for ${block.display_code}`"
    @click.self="emit('close')"
  >
    <div class="sheet-panel">
      <div class="detail-head" style="margin-bottom: 10px">
        <div>
          <strong class="detail-code" style="font-size: 18px">{{ block.display_code }}</strong>
          <span class="badge" style="margin-left: 6px">{{ block.audience_label }}</span>
          <span v-if="stateLabel" class="badge" style="margin-left: 4px" :class="`badge-${displayState === 'now' || displayState === 'next' ? 'accent' : displayState}`">
            {{ stateLabel }}
          </span>
        </div>
        <button type="button" class="sheet-btn sheet-btn-sm" aria-label="Close details" @click="emit('close')">
          <X :size="16" />
        </button>
      </div>
      <p class="detail-title" style="font-size: 15px">
        {{ block.course_id ? (block.course_title || 'Not added yet') : (block.label || 'Reserved block') }}
      </p>
      <ul class="detail-list">
        <li><Clock :size="15" /> {{ formatTime12h(block.start_time, true) }} – {{ formatTime12h(block.end_time, true) }}</li>
        <li><MapPin :size="15" /> Room: {{ block.room || 'Not added yet' }}</li>
        <li v-if="block.note" class="detail-note"><Info :size="15" /> Note: {{ block.note }}</li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.detail-popover {
  position: fixed;
  z-index: 800;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  padding: 13px 15px;
  box-shadow: var(--shadow-popover);
  pointer-events: none;
  font-size: 13px;
}

.sheet-backdrop {
  position: fixed;
  inset: 0;
  z-index: 950;
  background: rgba(15, 14, 13, 0.46);
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.sheet-panel {
  width: 100%;
  max-width: 560px;
  background: var(--surface);
  border-top: 1px solid var(--border-strong);
  border-radius: 14px 14px 0 0;
  padding: 18px 20px calc(22px + env(safe-area-inset-bottom));
  box-shadow: var(--shadow-popover);
}

.detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.detail-code {
  font-family: var(--font-grid);
  font-size: 16px;
}

.detail-title {
  margin: 4px 0 8px;
  color: var(--text-muted);
  font-size: 13.5px;
}

.detail-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.detail-list li {
  display: flex;
  align-items: flex-start;
  gap: 7px;
}

.detail-note {
  padding-top: 4px;
  border-top: 1px dashed var(--border);
  color: var(--text);
  font-weight: 500;
}
</style>
