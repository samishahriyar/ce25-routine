/**
 * All date/time calculations strictly use Asia/Dhaka (+06:00, no DST),
 * never relying on the visitor's device timezone.
 */
import type { BlockState, DisplayBlockState, RoutineBlock, SubsectionChoice } from '@/types'

const DHAKA_OFFSET_MS = 6 * 60 * 60 * 1000

export const PERIOD_DEFAULTS = [
  { number: 1, start: '08:00', end: '08:50', label: '8:00-8:50' },
  { number: 2, start: '09:00', end: '09:50', label: '9:00-9:50' },
  { number: 3, start: '10:00', end: '10:50', label: '10:00-10:50' },
  { number: 4, start: '11:00', end: '11:50', label: '11:00-11:50' },
  { number: 5, start: '12:00', end: '12:50', label: '12:00-12:50' },
  { number: 6, start: '13:00', end: '13:50', label: '1:00-1:50' },
  { number: 7, start: '14:00', end: '14:50', label: '2:00-2:50' },
  { number: 8, start: '15:00', end: '15:50', label: '3:00-3:50' },
  { number: 9, start: '16:00', end: '16:50', label: '4:00-4:50' },
]

export const DAY_NAMES = ['Saturday', 'Sunday', 'Monday', 'Tuesday', 'Wednesday']
export const DAY_SHORTS = ['Sat', 'Sun', 'Mon', 'Tue', 'Wed']

export interface DhakaClock {
  dateStr: string // YYYY-MM-DD
  timeStr: string // HH:MM
  minutesOfDay: number
  epochMs: number
  jsWeekday: number // 0=Sun..6=Sat
  gridWeekday: number | null // 0=Sat..4=Wed, null=Thu/Fri
}

export function getDhakaClock(nowMs: number = Date.now()): DhakaClock {
  const shifted = new Date(nowMs + DHAKA_OFFSET_MS)
  const y = shifted.getUTCFullYear()
  const m = String(shifted.getUTCMonth() + 1).padStart(2, '0')
  const d = String(shifted.getUTCDate()).padStart(2, '0')
  const hh = shifted.getUTCHours()
  const mm = shifted.getUTCMinutes()
  const jsWeekday = shifted.getUTCDay() // 0=Sun,1=Mon,2=Tue,3=Wed,4=Thu,5=Fri,6=Sat
  const map: Record<number, number | null> = { 6: 0, 0: 1, 1: 2, 2: 3, 3: 4, 4: null, 5: null }
  return {
    dateStr: `${y}-${m}-${d}`,
    timeStr: `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`,
    minutesOfDay: hh * 60 + mm,
    epochMs: nowMs,
    jsWeekday,
    gridWeekday: map[jsWeekday],
  }
}

export function parseDateYmd(ymd: string): Date {
  const [y, m, d] = ymd.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d))
}

export function addDaysYmd(ymd: string, delta: number): string {
  const dt = parseDateYmd(ymd)
  dt.setUTCDate(dt.getUTCDate() + delta)
  const y = dt.getUTCFullYear()
  const m = String(dt.getUTCMonth() + 1).padStart(2, '0')
  const d = String(dt.getUTCDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function rawWeekSaturdayYmd(ymd: string): string {
  const dt = parseDateYmd(ymd)
  const jsWd = dt.getUTCDay() // 0=Sun..6=Sat
  if (jsWd === 4) return addDaysYmd(ymd, 2) // Thu -> Sat
  if (jsWd === 5) return addDaysYmd(ymd, 1) // Fri -> Sat
  const daysSinceSat = (jsWd + 1) % 7 // Sat=6->0, Sun=0->1, Mon=1->2, Tue=2->3, Wed=3->4
  return addDaysYmd(ymd, -daysSinceSat)
}

export function currentWeekSaturdayYmd(todayYmd: string, termStartDate: string | null = null): string {
  const sat = rawWeekSaturdayYmd(todayYmd)
  if (termStartDate) {
    const termSat = rawWeekSaturdayYmd(termStartDate)
    if (sat < termSat) return termSat
  }
  return sat
}

export function formatShortDate(ymd: string): string {
  const dt = parseDateYmd(ymd)
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
  return `${dt.getUTCDate()} ${months[dt.getUTCMonth()]}`
}

export function formatWeekRange(startYmd: string, endYmd: string): string {
  const s = parseDateYmd(startYmd)
  const e = parseDateYmd(endYmd)
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
  if (s.getUTCFullYear() === e.getUTCFullYear() && s.getUTCMonth() === e.getUTCMonth()) {
    return `${s.getUTCDate()}–${e.getUTCDate()} ${months[e.getUTCMonth()]} ${e.getUTCFullYear()}`
  }
  if (s.getUTCFullYear() === e.getUTCFullYear()) {
    return `${s.getUTCDate()} ${months[s.getUTCMonth()]} – ${e.getUTCDate()} ${months[e.getUTCMonth()]} ${e.getUTCFullYear()}`
  }
  return `${formatShortDate(startYmd)} ${s.getUTCFullYear()} – ${formatShortDate(endYmd)} ${e.getUTCFullYear()}`
}

export function formatTime12h(hhmm: string, includePeriod = false): string {
  if (!hhmm) return ''
  const [hStr, mStr] = hhmm.split(':')
  const h = Number(hStr)
  const suffix = h >= 12 ? ' PM' : ' AM'
  const h12 = h % 12 || 12
  return `${h12}:${mStr}${includePeriod ? suffix : ''}`
}

export function formatDhakaDateTime(iso: string | null): string {
  if (!iso) return 'Never'
  try {
    return new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Dhaka',
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      hour12: true,
    }).format(new Date(iso))
  } catch {
    return iso
  }
}

export function timeToMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(':').map(Number)
  return h * 60 + m
}

export function timesForPeriodSpan(startPeriod: number, span: number): { start: string; end: string } {
  const pStart = PERIOD_DEFAULTS[Math.max(0, startPeriod - 1)]
  const endIdx = Math.min(8, startPeriod + span - 2)
  const pEnd = PERIOD_DEFAULTS[endIdx]
  return { start: pStart.start, end: pEnd.end }
}

/**
 * Filter a block by student's chosen subsection.
 * A selected subsection hides the other subsection's sessionals/classes.
 */
export function isBlockVisibleForSubsection(block: RoutineBlock, subsection: SubsectionChoice): boolean {
  if (subsection === 'both') return true
  if (block.audience === 'all') return true
  if (subsection === '1') return block.audience === 'sub1'
  return block.audience === 'sub2'
}

/**
 * Compute live visual state (Now / Next / Finished / Added / Cancelled / Unchanged)
 * for a block on a specific date, without network calls.
 */
export function computeBlockTemporalStatus(
  block: RoutineBlock,
  clock: DhakaClock,
  nextBlockId: string | null
): { isPast: boolean; isNow: boolean; isNext: boolean; displayState: DisplayBlockState } {
  if (!block.date || !block.course_id) {
    // Ordinary labels (e.g., "Reserved for CT") are not active classes and never get Now/Next/Finished badges.
    return { isPast: false, isNow: false, isNext: false, displayState: block.state as BlockState }
  }
  const endMin = timeToMinutes(block.end_time || '16:50')
  const startMin = timeToMinutes(block.start_time || '08:00')

  const isPast = block.date < clock.dateStr || (block.date === clock.dateStr && endMin <= clock.minutesOfDay)
  const isNow = block.date === clock.dateStr && startMin <= clock.minutesOfDay && clock.minutesOfDay < endMin
  const isNext = !isNow && !isPast && block.state !== 'cancelled' && block.block_id === nextBlockId

  if (block.state === 'cancelled') {
    return { isPast, isNow: false, isNext: false, displayState: 'cancelled' }
  }
  if (block.state === 'added') {
    return { isPast, isNow, isNext, displayState: isNow ? 'now' : isNext ? 'next' : 'added' }
  }
  if (isNow) return { isPast: false, isNow: true, isNext: false, displayState: 'now' }
  if (isNext) return { isPast: false, isNow: false, isNext: true, displayState: 'next' }
  if (isPast) return { isPast: true, isNow: false, isNext: false, displayState: 'finished' }
  return { isPast: false, isNow: false, isNext: false, displayState: 'unchanged' }
}

/**
 * Compute live CT countdown strictly starting at exactly 24 hours before CT start time.
 */
export function computeCtCountdown(
  startIso: string,
  status: 'scheduled' | 'cancelled',
  nowMs: number = Date.now()
): { show: boolean; label: string; remainingMs: number } {
  if (status !== 'scheduled') return { show: false, label: '', remainingMs: 0 }
  const targetMs = new Date(startIso).getTime()
  const diff = targetMs - nowMs
  const twentyFourHoursMs = 24 * 60 * 60 * 1000
  if (diff <= 0 || diff > twentyFourHoursMs) {
    return { show: false, label: '', remainingMs: Math.max(0, diff) }
  }
  const totalSec = Math.floor(diff / 1000)
  const hrs = Math.floor(totalSec / 3600)
  const mins = Math.floor((totalSec % 3600) / 60)
  const secs = totalSec % 60
  return {
    show: true,
    label: `${String(hrs).padStart(2, '0')}h ${String(mins).padStart(2, '0')}m ${String(secs).padStart(2, '0')}s`,
    remainingMs: diff,
  }
}

export function isMousePointerDevice(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  return window.matchMedia('(hover: hover) and (pointer: fine)').matches
}

export function isIosDevice(): boolean {
  if (typeof navigator === 'undefined') return false
  const ua = navigator.userAgent || ''
  return /iPhone|iPad|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
}

export function isStandalonePwa(): boolean {
  if (typeof window === 'undefined') return false
  return (
    window.matchMedia?.('(display-mode: standalone)').matches ||
    (window.navigator as any).standalone === true
  )
}

export interface TextSegment {
  text: string
  href?: string
}

export function linkifyPlainText(text: string): TextSegment[] {
  if (!text) return []
  const regex = /(https?:\/\/[^\s<>'"]+)/gi
  const segments: TextSegment[] = []
  let lastIndex = 0
  let match: RegExpExecArray | null
  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      segments.push({ text: text.slice(lastIndex, match.index) })
    }
    let url = match[0]
    while (/[.,;:!?)]$/.test(url)) {
      url = url.slice(0, -1)
    }
    segments.push({ text: url, href: url })
    lastIndex = match.index + url.length
  }
  if (lastIndex < text.length) {
    segments.push({ text: text.slice(lastIndex) })
  }
  return segments
}
