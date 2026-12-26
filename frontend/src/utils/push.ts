import { initializeApp, getApps } from 'firebase/app'
import { getMessaging, getToken, onMessage, deleteToken } from 'firebase/messaging'
import { apiFetch } from '@/api/client'
import { appState, setPushState, showToast, syncAllForViewingSection } from '@/stores/app'
import { isIosDevice, isStandalonePwa } from '@/utils/time'

let foregroundBound = false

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
  bindForegroundListener()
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
  if (foregroundBound) return
  const meta = appState.meta
  if (!meta?.firebase_enabled || !meta.firebase_config) return
  try {
    const app = getApps().length ? getApps()[0] : initializeApp(meta.firebase_config)
    const messaging = getMessaging(app)
    onMessage(messaging, (payload) => {
      const data = payload?.data || {}
      // Foreground never shows a duplicate OS notification — refresh data + show in-app toast
      syncAllForViewingSection(false)
      showToast(data.title ? `Notice: ${data.title}` : 'New notice published.', 'info', 6000)
    })
    foregroundBound = true
  } catch {
    // ignore if browser blocks messaging in current context
  }
}
