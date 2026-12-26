import { initializeApp, getApps } from 'firebase/app'
import { getMessaging, getToken, onMessage, deleteToken } from 'firebase/messaging'
import { apiFetch } from '@/api/client'
import { appState, setPushState, showToast, syncAllForViewingSection } from '@/stores/app'
import { isIosDevice, isStandalonePwa } from '@/utils/time'

let foregroundBound = false
let swMessageBound = false
let audioCtx: AudioContext | null = null
let audioUnlockBound = false
const seenPushKeys = new Map<string, number>()

const DEDUPE_WINDOW_MS = 15000

function getAudioContext(): AudioContext | null {
  if (typeof window === 'undefined') return null
  const Ctor = window.AudioContext || (window as any).webkitAudioContext
  if (!Ctor) return null
  if (!audioCtx) {
    try {
      audioCtx = new Ctor()
    } catch {
      return null
    }
  }
  return audioCtx
}

export function bindAudioUnlock(): void {
  if (audioUnlockBound || typeof window === 'undefined') return
  const unlock = () => {
    const ctx = getAudioContext()
    if (ctx && ctx.state === 'suspended') {
      ctx.resume().catch(() => {})
    }
  }
  window.addEventListener('pointerdown', unlock, { passive: true })
  window.addEventListener('keydown', unlock, { passive: true })
  audioUnlockBound = true
}

export async function playNotificationSound(): Promise<boolean> {
  const ctx = getAudioContext()
  if (!ctx) return false
  try {
    if (ctx.state === 'suspended') {
      await ctx.resume()
    }
    const now = ctx.currentTime
    // Crisp two-tone chime (A5 -> D6), zero external audio files needed
    const notes = [
      { freq: 880, start: now, dur: 0.14, gain: 0.18 },
      { freq: 1174.66, start: now + 0.14, dur: 0.24, gain: 0.22 },
    ]
    for (const n of notes) {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = 'triangle'
      osc.frequency.setValueAtTime(n.freq, n.start)
      gain.gain.setValueAtTime(0.0001, n.start)
      gain.gain.exponentialRampToValueAtTime(n.gain, n.start + 0.015)
      gain.gain.exponentialRampToValueAtTime(0.0001, n.start + n.dur)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(n.start)
      osc.stop(n.start + n.dur + 0.02)
    }
    return true
  } catch {
    return false
  }
}

async function showSystemPopup(data: Record<string, string>, force = false): Promise<boolean> {
  if (!('Notification' in window) || Notification.permission !== 'granted') return false
  const title = data.title || "CE'25 Routine"
  const body = data.body || 'New update published.'
  const targetUrl = data.url || '/notices'
  const tag = data.tag || (data.notice_id ? `ce25-notice-${data.notice_id}` : `ce25-notice-${force ? Date.now() : 'latest'}`)
  const options = {
    body,
    icon: '/icons/icon-192.png',
    badge: '/icons/icon-192.png',
    tag,
    renotify: true,
    silent: false,
    requireInteraction: true,
    vibrate: [200, 100, 200],
    data: { url: targetUrl, notice_id: data.notice_id },
  } as NotificationOptions

  try {
    if ('serviceWorker' in navigator) {
      const reg = await navigator.serviceWorker.ready
      await reg.showNotification(title, options)
      return true
    }
  } catch {
    // Fall back to direct Notification constructor if SW is not ready
  }
  try {
    new Notification(title, options)
    return true
  } catch {
    return false
  }
}

function shouldSkipDuplicate(data: Record<string, string>): boolean {
  const now = Date.now()
  for (const [k, ts] of seenPushKeys.entries()) {
    if (now - ts > DEDUPE_WINDOW_MS) seenPushKeys.delete(k)
  }
  const key = `${data.tag || data.notice_id || ''}:${data.title || ''}:${data.body || ''}`
  if (seenPushKeys.has(key)) return true
  seenPushKeys.set(key, now)
  return false
}

export function handleIncomingPush(
  data: Record<string, string> = {},
  options: { shownBySw?: boolean } = {}
): void {
  const isDup = shouldSkipDuplicate(data)
  if (isDup) return
  syncAllForViewingSection(false)
  const title = data.title || 'New notice published.'
  const body = data.body ? ` — ${data.body}` : ''
  showToast(`Notice: ${title}${body}`, 'info', 10000)
  void playNotificationSound()
  if (!options.shownBySw) {
    void showSystemPopup(data)
  }
}

export async function testNotificationAlert(): Promise<{ ok: boolean; message: string }> {
  if (!('Notification' in window)) {
    return { ok: false, message: 'This browser does not support notifications.' }
  }
  if (Notification.permission !== 'granted') {
    const permission = await Notification.requestPermission()
    if (permission !== 'granted') {
      return { ok: false, message: 'Notification permission was denied. Enable it in browser settings.' }
    }
  }
  const soundOk = await playNotificationSound()
  const popupOk = await showSystemPopup(
    {
      title: "CE'25 Routine — Test Alert",
      body: 'If you see this popup and hear a chime, alerts are working.',
      url: '/settings',
      tag: `ce25-test-${Date.now()}`,
    },
    true
  )
  showToast('Test notification alert triggered.', popupOk ? 'success' : 'warning', 6000)
  if (popupOk && soundOk) {
    return { ok: true, message: 'Test popup and sound triggered. If no OS popup appeared, check browser/OS notification & Do Not Disturb settings.' }
  }
  if (popupOk) {
    return { ok: true, message: 'Test popup triggered (sound was blocked by browser autoplay or audio settings).' }
  }
  return { ok: false, message: 'Could not display a system notification popup. Check browser notification settings.' }
}

export function bindServiceWorkerMessages(): void {
  if (swMessageBound || !('serviceWorker' in navigator)) return
  navigator.serviceWorker.addEventListener('message', (event) => {
    const msg = event.data
    if (msg?.type === 'PUSH_RECEIVED') {
      handleIncomingPush(msg.data || {}, { shownBySw: Boolean(msg.shownBySw) })
    }
  })
  swMessageBound = true
}

export function getIosInstallHint(): string | null {
  if (isIosDevice() && !isStandalonePwa()) {
    return 'On iPhone/iPad (iOS 16.4+), tap Share → Add to Home Screen, open the installed app, then tap Enable notifications.'
  }
  return null
}

export async function registerServiceWorker(): Promise<ServiceWorkerRegistration | null> {
  if (!('serviceWorker' in navigator)) return null
  try {
    // Service worker updates silently (skipWaiting + clientsClaim) with no reload prompt
    return await navigator.serviceWorker.register('/sw.js', { scope: '/' })
  } catch {
    return null
  }
}

export async function enableNotifications(): Promise<{ ok: boolean; message: string }> {
  const iosHint = getIosInstallHint()
  if (iosHint) return { ok: false, message: iosHint }

  if (!('Notification' in window) || !('serviceWorker' in navigator)) {
    return { ok: false, message: 'This browser does not support web push notifications.' }
  }

  const meta = appState.meta
  if (!meta?.firebase_enabled || !meta.firebase_config || !meta.vapid_key) {
    return { ok: false, message: 'Push notifications are not configured on the server yet.' }
  }

  // Ask permission ONLY from explicit user click
  const ctx = getAudioContext()
  if (ctx && ctx.state === 'suspended') {
    ctx.resume().catch(() => {})
  }
  const permission = await Notification.requestPermission()
  if (permission !== 'granted') {
    return { ok: false, message: 'Notification permission was denied. Enable it in browser settings to subscribe.' }
  }

  const reg = await navigator.serviceWorker.ready
  const app = getApps().length ? getApps()[0] : initializeApp(meta.firebase_config)
  const messaging = getMessaging(app)

  const token = await getToken(messaging, {
    vapidKey: meta.vapid_key,
    serviceWorkerRegistration: reg,
  })
  if (!token) {
    return { ok: false, message: 'Could not obtain a push token from Firebase.' }
  }

  await apiFetch('/push/devices/', {
    method: 'POST',
    body: {
      token,
      section: appState.savedSection,
      subsection: appState.savedSubsection,
    },
  })
  setPushState(true, token)
  bindServiceWorkerMessages()
  bindForegroundListener()
  void playNotificationSound()
  return { ok: true, message: `Notifications enabled for Section ${appState.savedSection}.` }
}

export async function disableNotifications(): Promise<{ ok: boolean; message: string }> {
  try {
    if (appState.pushToken) {
      await apiFetch('/push/devices/unregister/', {
        method: 'POST',
        body: { token: appState.pushToken },
      }).catch(() => {})
    }
    const meta = appState.meta
    if (meta?.firebase_enabled && meta.firebase_config && getApps().length) {
      const messaging = getMessaging(getApps()[0])
      await deleteToken(messaging).catch(() => {})
    }
    setPushState(false, '')
    return { ok: true, message: 'Notifications disabled for this device.' }
  } catch (err: any) {
    setPushState(false, '')
    return { ok: false, message: err?.message || 'Could not disable notifications cleanly.' }
  }
}

export function bindForegroundListener() {
  bindServiceWorkerMessages()
  if (foregroundBound) return
  const meta = appState.meta
  if (!meta?.firebase_enabled || !meta.firebase_config) return
  try {
    const app = getApps().length ? getApps()[0] : initializeApp(meta.firebase_config)
    const messaging = getMessaging(app)
    onMessage(messaging, (payload) => {
      handleIncomingPush((payload?.data || {}) as Record<string, string>, { shownBySw: false })
    })
    foregroundBound = true
  } catch {
    // ignore if browser blocks messaging in current context
  }
}
