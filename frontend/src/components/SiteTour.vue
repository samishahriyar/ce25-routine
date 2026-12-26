<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronLeft, ChevronRight, X } from 'lucide-vue-next'
import { appState, closeTour } from '@/stores/app'

interface TourStep {
  selectors: string[]
  title: string
  body: string
  preferPlacement?: 'auto' | 'top' | 'bottom'
}

const STEPS: TourStep[] = [
  {
    selectors: ['[data-tour="section-switcher"]'],
    title: 'Your Section & Week Dates',
    body: 'See your current Sat–Wed week dates at a glance. Tap A, B, or C to preview another section without changing your saved choice.',
  },
  {
    selectors: ['[data-tour="week-tabs"]'],
    title: 'This Week, Next Week & Regular',
    body: 'This week and Next week show real dates with live CR changes (added, cancelled, or rescheduled classes). Regular shows the permanent weekly template and A4 landscape print view.',
  },
  {
    selectors: ['[data-tour="mode-toggle"]', '[data-tour="routine-area"]'],
    title: 'Day View, Full Grid & Details',
    body: 'On phones, swipe left/right between days or tap Grid for the full 9-period table. Tap (or hover on desktop) any class block to view its course title, room, exact time, and change note.',
  },
  {
    selectors: ['[data-tour="legend"]'],
    title: 'Live Status Labels',
    body: 'Blocks automatically update to Now, Next, and Finished using Asia/Dhaka time with no page reload. Added classes show green and Cancelled classes stay visible in red.',
  },
  {
    selectors: ['[data-tour="nav-cts"]'],
    title: 'CT Tracker & Live Countdowns',
    body: 'Check upcoming and past Class Tests for your section (or all sections). Starting 24 hours before a scheduled CT, a live hours:minutes:seconds countdown appears.',
  },
  {
    selectors: ['[data-tour="nav-notices"]'],
    title: 'Notice Board',
    body: 'Pinned notices appear first with unread badges and PDF/image attachments. Each notice has its own shareable link (like /notices/12).',
  },
  {
    selectors: ['[data-tour="nav-settings"]'],
    title: 'Settings, Theme & Alerts',
    body: 'Change your saved section or subsection, switch between System/Light/Dark themes, enable section-only push notifications, or replay this tour anytime.',
  },
  {
    selectors: ['[data-tour="nav-cr"]', '[data-tour="nav-settings"]'],
    title: 'CR Panel',
    body: 'Class Representatives can log in from the CR Panel button (in the header on laptops, or inside Settings on phones) to edit routines, changes, CTs, notices, and courses.',
  },
]

const router = useRouter()
const stepIdx = ref(0)
const spotRect = ref<{ top: number; left: number; width: number; height: number } | null>(null)
const viewportW = ref(typeof window !== 'undefined' ? window.innerWidth : 1024)
const viewportH = ref(typeof window !== 'undefined' ? window.innerHeight : 768)

const currentStep = computed(() => STEPS[stepIdx.value])
const isFirst = computed(() => stepIdx.value === 0)
const isLast = computed(() => stepIdx.value === STEPS.length - 1)
const progressPct = computed(() => `${Math.round(((stepIdx.value + 1) / STEPS.length) * 100)}%`)
const isPhone = computed(() => viewportW.value < 768)

function isFixedOrSticky(el: Element): boolean {
  let cur: Element | null = el
  while (cur && cur !== document.body) {
    const pos = window.getComputedStyle(cur).position
    if (pos === 'fixed' || pos === 'sticky') return true
    cur = cur.parentElement
  }
  return false
}

function findVisibleTarget(selectors: string[]): HTMLElement | null {
  for (const sel of selectors) {
    const matches = document.querySelectorAll<HTMLElement>(sel)
    for (const el of matches) {
      const r = el.getBoundingClientRect()
      if (r.width > 0 && r.height > 0) return el
    }
  }
  return null
}

function measureTarget(shouldScroll = false) {
  viewportW.value = window.innerWidth
  viewportH.value = window.innerHeight
  const el = findVisibleTarget(currentStep.value.selectors)
  if (!el) {
    spotRect.value = null
    return
  }

  const updateRect = () => {
    const r = el.getBoundingClientRect()
    if (r.width <= 0 || r.height <= 0) {
      spotRect.value = null
      return
    }
    const pad = 4
    const top = Math.max(2, r.top - pad)
    const left = Math.max(2, r.left - pad)
    const maxW = window.innerWidth - left - 2
    const maxH = window.innerHeight - top - 2
    spotRect.value = {
      top,
      left,
      width: Math.min(r.width + pad * 2, maxW),
      height: Math.min(r.height + pad * 2, maxH),
    }
  }

  if (shouldScroll && !isFixedOrSticky(el)) {
    const r = el.getBoundingClientRect()
    const inView = r.top >= 64 && r.bottom <= window.innerHeight - 90
    if (!inView) {
      const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      el.scrollIntoView({ block: 'center', behavior: reduced ? 'auto' : 'smooth' })
      window.setTimeout(updateRect, reduced ? 0 : 280)
      updateRect()
      return
    }
  }
  updateRect()
}

const spotlightStyle = computed(() => {
  if (!spotRect.value) return {}
  return {
    top: `${spotRect.value.top}px`,
    left: `${spotRect.value.left}px`,
    width: `${spotRect.value.width}px`,
    height: `${spotRect.value.height}px`,
  }
})

const cardStyle = computed(() => {
  const vw = viewportW.value
  const vh = viewportH.value
  const cardW = Math.min(348, vw - 24)
  const r = spotRect.value

  // Centered fallback if no element on screen
  if (!r) {
    return {
      width: `${cardW}px`,
      left: `${Math.round((vw - cardW) / 2)}px`,
      top: '50%',
      transform: 'translateY(-50%)',
    }
  }

  // Phone layout: anchor cleanly opposite the highlighted element so it never overlaps it
  if (isPhone.value) {
    const centerY = r.top + r.height / 2
    if (centerY > vh * 0.56) {
      return {
        width: `${cardW}px`,
        left: `${Math.round((vw - cardW) / 2)}px`,
        top: '16px',
      }
    }
    return {
      width: `${cardW}px`,
      left: `${Math.round((vw - cardW) / 2)}px`,
      bottom: `calc(14px + env(safe-area-inset-bottom))`,
    }
  }

  // Tablet / desktop: place directly below (or above if near bottom), clamped inside viewport
  const spaceBelow = vh - (r.top + r.height)
  const left = Math.max(12, Math.min(vw - cardW - 12, r.left + r.width / 2 - cardW / 2))
  if (spaceBelow >= 210) {
    return {
      width: `${cardW}px`,
      left: `${Math.round(left)}px`,
      top: `${Math.round(Math.min(vh - 200, r.top + r.height + 12))}px`,
    }
  }
  return {
    width: `${cardW}px`,
    left: `${Math.round(left)}px`,
    bottom: `${Math.round(Math.max(12, vh - r.top + 12))}px`,
  }
})

function next() {
  if (isLast.value) {
    finish()
  } else {
    stepIdx.value++
  }
}

function prev() {
  if (!isFirst.value) stepIdx.value--
}

function finish() {
  closeTour()
}

function onKeydown(e: KeyboardEvent) {
  if (!appState.tourOpen) return
  if (e.key === 'Escape') {
    e.preventDefault()
    finish()
  } else if (e.key === 'ArrowRight') {
    e.preventDefault()
    next()
  } else if (e.key === 'ArrowLeft') {
    e.preventDefault()
    prev()
  }
}

function onResizeOrScroll() {
  if (appState.tourOpen) measureTarget(false)
}

watch(
  () => appState.tourOpen,
  async (open) => {
    if (!open) return
    stepIdx.value = 0
    if (router.currentRoute.value.path !== '/') {
      await router.push('/')
    }
    await nextTick()
    window.setTimeout(() => measureTarget(true), 80)
  },
  { immediate: true }
)

watch(stepIdx, async () => {
  await nextTick()
  measureTarget(true)
})

onMounted(() => {
  window.addEventListener('resize', onResizeOrScroll, { passive: true })
  window.addEventListener('scroll', onResizeOrScroll, { passive: true, capture: true })
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResizeOrScroll)
  window.removeEventListener('scroll', onResizeOrScroll, true)
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="appState.tourOpen"
      class="tour-layer no-print"
      role="dialog"
      aria-modal="true"
      :aria-label="`Site tour step ${stepIdx + 1} of ${STEPS.length}: ${currentStep.title}`"
    >
      <!-- Click-blocking overlay (solid tint only when target is absent) -->
      <div class="tour-backdrop" :class="{ 'has-spot': Boolean(spotRect) }" @click="finish" />

      <!-- Crisp spotlight cutout around target element -->
      <div v-if="spotRect" class="tour-spotlight" :style="spotlightStyle" aria-hidden="true" />

      <!-- Responsive step card -->
      <div class="tour-card" :style="cardStyle">
        <div class="tour-progress-track" aria-hidden="true">
          <div class="tour-progress-fill" :style="{ width: progressPct }" />
        </div>

        <div class="tour-head">
          <div>
            <span class="tour-step-tag">TOUR · {{ stepIdx + 1 }} / {{ STEPS.length }}</span>
            <h3 class="tour-title">{{ currentStep.title }}</h3>
          </div>
          <button type="button" class="tour-close" aria-label="Skip site tour" @click="finish">
            <X :size="18" />
          </button>
        </div>

        <p class="tour-body">{{ currentStep.body }}</p>

        <div class="tour-actions">
          <button type="button" class="sheet-btn sheet-btn-sm tour-skip" @click="finish">
            Skip
          </button>
          <div class="tour-nav-btns">
            <button
              type="button"
              class="sheet-btn sheet-btn-sm"
              :disabled="isFirst"
              @click="prev"
            >
              <ChevronLeft :size="15" /> Back
            </button>
            <button
              type="button"
              class="sheet-btn sheet-btn-primary sheet-btn-sm"
              @click="next"
            >
              {{ isLast ? 'Done' : 'Next' }}
              <ChevronRight v-if="!isLast" :size="15" />
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.tour-layer {
  position: fixed;
  inset: 0;
  z-index: 980;
  pointer-events: auto;
}

.tour-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(16, 22, 29, 0.62);
}

.tour-backdrop.has-spot {
  background: transparent;
}

.tour-spotlight {
  position: fixed;
  z-index: 981;
  border: 2px solid var(--accent);
  border-radius: var(--radius);
  box-shadow: 0 0 0 9999px rgba(16, 22, 29, 0.62);
  pointer-events: none;
  transition: top 0.2s ease, left 0.2s ease, width 0.2s ease, height 0.2s ease;
}

.tour-card {
  position: fixed;
  z-index: 990;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-top: 3px solid var(--accent);
  border-radius: var(--radius);
  box-shadow: var(--shadow-popover);
  padding: 12px 14px 14px;
  max-height: calc(100dvh - 32px);
  overflow-y: auto;
}

.tour-progress-track {
  height: 3px;
  background: var(--surface-subtle);
  margin: -12px -14px 10px;
  overflow: hidden;
}

.tour-progress-fill {
  height: 100%;
  background: var(--accent);
  transition: width 0.2s ease;
}

.tour-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.tour-step-tag {
  display: block;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.tour-title {
  margin: 2px 0 0;
  font-size: 16px;
  line-height: 1.25;
}

.tour-close {
  border: 0;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  min-width: 36px;
  min-height: 36px;
  margin: -4px -6px 0 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius);
}

.tour-close:hover {
  background: var(--surface-subtle);
  color: var(--text);
}

.tour-body {
  margin: 8px 0 12px;
  font-size: 13.5px;
  color: var(--text-muted);
  line-height: 1.45;
}

.tour-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.tour-nav-btns {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.tour-actions .sheet-btn {
  min-height: 40px;
}

@media (max-width: 767px) {
  .tour-actions .sheet-btn {
    min-height: 44px;
  }
}

.tour-skip {
  border-color: transparent;
  color: var(--text-muted);
  padding: 0 8px;
}
</style>
