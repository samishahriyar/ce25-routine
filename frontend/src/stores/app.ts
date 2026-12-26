import { reactive, computed } from 'vue'
import { apiFetch, cachedGet } from '@/api/client'
import { idbGet, idbSet } from '@/db/indexedDb'
import type {
  CTRecord,
  MetaResponse,
  NoticeRecord,
  PaginatedResponse,
  RegularRoutineResponse,
  SectionCode,
  SubsectionChoice,
  ThemeChoice,
  UserInfo,
  WeekRoutineResponse,
} from '@/types'
import {
  addDaysYmd,
  currentWeekSaturdayYmd,
  getDhakaClock,
} from '@/utils/time'

const STORAGE_SECTION = 'ce25_section'
const STORAGE_SUBSECTION = 'ce25_subsection'
const STORAGE_SETUP_DONE = 'ce25_setup_done'
const STORAGE_THEME = 'ce25_theme'
const STORAGE_READ_NOTICES = 'ce25_read_notices'
const STORAGE_PUSH_TOKEN = 'ce25_fcm_token'
const STORAGE_PUSH_ENABLED = 'ce25_push_enabled'
const STORAGE_TOUR_DONE = 'ce25_tour_done'

function readLocal(key: string, fallback = ''): string {
  try {
    return localStorage.getItem(key) ?? fallback
  } catch {
    return fallback
  }
}

function writeLocal(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    // ignore storage quota / privacy errors
  }
}

function loadReadNoticeIds(): number[] {
  try {
    const raw = localStorage.getItem(STORAGE_READ_NOTICES)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed.filter((n) => typeof n === 'number') : []
  } catch {
    return []
  }
}

export interface ToastItem {
  id: number
  text: string
  kind: 'info' | 'success' | 'error' | 'warning'
}

export const appState = reactive({
  // Student preferences (saved in localStorage)
  setupDone: readLocal(STORAGE_SETUP_DONE) === '1',
  savedSection: (readLocal(STORAGE_SECTION, 'A') as SectionCode) || 'A',
  savedSubsection: (readLocal(STORAGE_SUBSECTION, 'both') as SubsectionChoice) || 'both',
  viewingSection: (readLocal(STORAGE_SECTION, 'A') as SectionCode) || 'A',
  theme: (readLocal(STORAGE_THEME, 'system') as ThemeChoice) || 'system',
  isDark: false,

  // Sync & offline status
  online: typeof navigator !== 'undefined' ? navigator.onLine : true,
  meta: null as MetaResponse | null,
  lastUpdated: null as string | null,
  syncing: false,
  syncError: '' as string,

  // Cached resources for active viewingSection
  regularRoutine: null as RegularRoutineResponse | null,
  thisWeek: null as WeekRoutineResponse | null,
  nextWeek: null as WeekRoutineResponse | null,
  upcomingCts: [] as CTRecord[],
  notices: [] as NoticeRecord[],
  noticesCount: 0,
  readNoticeIds: loadReadNoticeIds(),

  // Live local clock (zero network calls)
  nowMs: Date.now(),

  // Auth / CR session
  authLoaded: false,
  user: null as UserInfo | null,
  allowCredentialReset: false,

  // PWA / Push
  pushEnabled: readLocal(STORAGE_PUSH_ENABLED) === '1',
  pushToken: readLocal(STORAGE_PUSH_TOKEN, ''),

  // Interactive site tour
  tourDone: readLocal(STORAGE_TOUR_DONE) === '1',
  tourOpen: false,

  // Toasts
  toasts: [] as ToastItem[],
})

export function startTour() {
  appState.tourOpen = true
}

export function closeTour() {
  appState.tourOpen = false
  appState.tourDone = true
  writeLocal(STORAGE_TOUR_DONE, '1')
}

let toastSeq = 1
let clockInterval: number | null = null
let countdownInterval: number | null = null

export function showToast(text: string, kind: ToastItem['kind'] = 'info', durationMs = 4500) {
  const id = toastSeq++
  appState.toasts.push({ id, text, kind })
  window.setTimeout(() => {
    const idx = appState.toasts.findIndex((t) => t.id === id)
    if (idx !== -1) appState.toasts.splice(idx, 1)
  }, durationMs)
}

export function dismissToast(id: number) {
  const idx = appState.toasts.findIndex((t) => t.id === id)
  if (idx !== -1) appState.toasts.splice(idx, 1)
}

export const dhakaClock = computed(() => getDhakaClock(appState.nowMs))

export const unreadNoticesCount = computed(() => {
  const readSet = new Set(appState.readNoticeIds)
  return appState.notices.filter(
    (n) => n.target_sections.includes(appState.savedSection) && !readSet.has(n.id)
  ).length
})

export function markNoticeRead(id: number) {
  if (!appState.readNoticeIds.includes(id)) {
    appState.readNoticeIds = [...appState.readNoticeIds, id].slice(-300)
    writeLocal(STORAGE_READ_NOTICES, JSON.stringify(appState.readNoticeIds))
  }
}

export function isNoticeUnread(id: number): boolean {
  return !appState.readNoticeIds.includes(id)
}

export function applyTheme(choice: ThemeChoice) {
  appState.theme = choice
  writeLocal(STORAGE_THEME, choice)
  const dark =
    choice === 'dark' ||
    (choice === 'system' &&
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-color-scheme: dark)').matches)
  appState.isDark = dark
  document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light')
  document.documentElement.style.colorScheme = dark ? 'dark' : 'light'
}

export function toggleTheme() {
  applyTheme(appState.isDark ? 'light' : 'dark')
}

export function saveStudentPreferences(
  section: SectionCode,
  subsection: SubsectionChoice,
  options: { fromSetup?: boolean } = {}
) {
  const sectionChanged = appState.savedSection !== section
  appState.savedSection = section
  appState.savedSubsection = subsection
  appState.viewingSection = section
  appState.setupDone = true
  writeLocal(STORAGE_SECTION, section)
  writeLocal(STORAGE_SUBSECTION, subsection)
  writeLocal(STORAGE_SETUP_DONE, '1')

  // Refresh data for newly selected section
  syncAllForViewingSection(false)

  // Auto-launch the site tour once right after first-visit setup only
  if (options.fromSetup && !appState.tourDone) {
    appState.tourOpen = true
  }

  // Move FCM topic subscription automatically if push is active
  if (sectionChanged && appState.pushEnabled && appState.pushToken) {
    apiFetch('/push/devices/', {
      method: 'POST',
      body: { token: appState.pushToken, section, subsection },
    }).catch(() => {
      // Will retry next time user checks notifications
    })
  }
}

export function switchViewingSection(section: SectionCode) {
  appState.viewingSection = section
  syncAllForViewingSection(false)
}

export function startLocalClocks() {
  if (clockInterval === null) {
    clockInterval = window.setInterval(() => {
      appState.nowMs = Date.now()
    }, 15_000)
  }
}

export function startCountdownTicker(callback: () => void): () => void {
  const id = window.setInterval(callback, 1000)
  countdownInterval = id
  return () => {
    window.clearInterval(id)
    if (countdownInterval === id) countdownInterval = null
  }
}

export async function fetchMeta(force = false): Promise<MetaResponse | null> {
  const cached = await idbGet<MetaResponse>('meta')
  try {
    const res = await apiFetch<MetaResponse>('/meta/', {
      etag: !force ? cached?.etag || null : null,
    })
    if (res.status === 304 && cached) {
      appState.meta = cached.data
      appState.lastUpdated = cached.data.last_updated || cached.savedAt
      return cached.data
    }
    const meta = res.data as MetaResponse
    appState.meta = meta
    appState.lastUpdated = meta.last_updated || new Date().toISOString()
    await idbSet<MetaResponse>({
      key: 'meta',
      data: meta,
      etag: res.etag,
      resourceVersion: meta.data_version,
      savedAt: new Date().toISOString(),
    })
    return meta
  } catch {
    if (cached) {
      appState.meta = cached.data
      appState.lastUpdated = cached.data.last_updated || cached.savedAt
      return cached.data
    }
    return null
  }
}

function versionSum(meta: MetaResponse | null, keys: string[]): number {
  if (!meta?.resources) return 0
  return keys.reduce((acc, k) => acc + (meta.resources[k]?.version || 0), 0)
}

export async function syncAllForViewingSection(forceRefresh = false): Promise<void> {
  appState.syncing = true
  appState.syncError = ''
  try {
    const meta = await fetchMeta(forceRefresh)
    const section = appState.viewingSection
    const clock = getDhakaClock(meta?.server_time ? new Date(meta.server_time).getTime() : Date.now())
    const thisWeekStart = currentWeekSaturdayYmd(clock.dateStr, meta?.term_start_date || null)
    const nextWeekStart = addDaysYmd(thisWeekStart, 7)

    const rrVer = versionSum(meta, ['routine_regular', 'courses'])
    const wkVer = versionSum(meta, ['routine_regular', 'routine_changes', 'cts', 'courses', 'settings'])
    const ctVer = versionSum(meta, ['cts', 'courses'])
    const ntVer = versionSum(meta, ['notices'])

    const [regRes, w1Res, w2Res, ctRes, ntRes] = await Promise.allSettled([
      cachedGet<RegularRoutineResponse>(
        `regular:${section}`,
        `/routine/regular/?section=${section}`,
        rrVer,
        forceRefresh
      ),
      cachedGet<WeekRoutineResponse>(
        `week:${section}:${thisWeekStart}`,
        `/routine/week/?section=${section}&start=${thisWeekStart}`,
        wkVer,
        forceRefresh
      ),
      cachedGet<WeekRoutineResponse>(
        `week:${section}:${nextWeekStart}`,
        `/routine/week/?section=${section}&start=${nextWeekStart}`,
        wkVer,
        forceRefresh
      ),
      cachedGet<CTRecord[]>(
        `cts:upcoming:all`,
        `/cts/?scope=upcoming`,
        ctVer,
        forceRefresh
      ),
      cachedGet<PaginatedResponse<NoticeRecord>>(
        `notices:page1`,
        `/notices/?page=1&page_size=20`,
        ntVer,
        forceRefresh
      ),
    ])

    if (regRes.status === 'fulfilled') appState.regularRoutine = regRes.value.data
    if (w1Res.status === 'fulfilled') appState.thisWeek = w1Res.value.data
    if (w2Res.status === 'fulfilled') appState.nextWeek = w2Res.value.data
    if (ctRes.status === 'fulfilled') appState.upcomingCts = ctRes.value.data
    if (ntRes.status === 'fulfilled') {
      appState.notices = ntRes.value.data.results
      appState.noticesCount = ntRes.value.data.count
    }

    if (
      regRes.status === 'rejected' &&
      w1Res.status === 'rejected' &&
      !appState.regularRoutine &&
      !appState.thisWeek
    ) {
      appState.syncError = 'Could not load routine data. Check your internet connection and try again.'
    }
  } finally {
    appState.syncing = false
  }
}

export async function loadAuthMe(): Promise<UserInfo | null> {
  try {
    const res = await apiFetch<{
      authenticated: boolean
      user: UserInfo | null
      allow_credential_reset?: boolean
    }>('/auth/me/')
    appState.user = res.data?.user || null
    appState.allowCredentialReset = Boolean(res.data?.allow_credential_reset)
    appState.authLoaded = true
    return appState.user
  } catch {
    appState.authLoaded = true
    return null
  }
}

export function setPushState(enabled: boolean, token = '') {
  appState.pushEnabled = enabled
  appState.pushToken = token
  writeLocal(STORAGE_PUSH_ENABLED, enabled ? '1' : '0')
  writeLocal(STORAGE_PUSH_TOKEN, token)
}

export function initSystemListeners() {
  window.addEventListener('online', () => {
    appState.online = true
    syncAllForViewingSection(false)
  })
  window.addEventListener('offline', () => {
    appState.online = false
  })
  // Selective meta check when returning to foreground (NO interval polling!)
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      appState.nowMs = Date.now()
      if (navigator.onLine) {
        syncAllForViewingSection(false)
      }
    }
  })
  // React to theme OS changes when theme === 'system'
  const mq = window.matchMedia?.('(prefers-color-scheme: dark)')
  mq?.addEventListener?.('change', () => {
    if (appState.theme === 'system') applyTheme('system')
  })
  // Listen for SW messages when push arrives in background/foreground
  navigator.serviceWorker?.addEventListener?.('message', (event) => {
    if (event.data?.type === 'PUSH_RECEIVED') {
      syncAllForViewingSection(false)
      const data = event.data.data || {}
      showToast(data.title ? `Notice: ${data.title}` : 'New notice received.', 'info', 6000)
    }
  })
}
