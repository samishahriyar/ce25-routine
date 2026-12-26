import { cleanupOutdatedCaches, precacheAndRoute, createHandlerBoundToURL } from 'workbox-precaching'
import { clientsClaim } from 'workbox-core'
import { NavigationRoute, registerRoute } from 'workbox-routing'
import { initializeApp } from 'firebase/app'
import { getMessaging, onBackgroundMessage } from 'firebase/messaging/sw'

declare const self: ServiceWorkerGlobalScope & {
  __WB_MANIFEST: Array<any>
  __CE25_FIREBASE_CONFIG__?: {
    enabled: boolean
    firebaseConfig: Record<string, string>
    vapidKey: string
  }
  importScripts: (...urls: string[]) => void
}

// Activate updated service workers silently with no reload prompt
self.skipWaiting()
clientsClaim()
cleanupOutdatedCaches()
precacheAndRoute(self.__WB_MANIFEST)

// SPA navigation fallback — never intercept API, admin, media, static, or sw-config.js
const navHandler = createHandlerBoundToURL('/index.html')
registerRoute(
  new NavigationRoute(navHandler, {
    denylist: [/^\/api\//, /^\/admin\//, /^\/media\//, /^\/static\//, /^\/sw-config\.js$/],
  })
)

// Runtime Firebase Messaging setup (uses /sw-config.js served by Django so no Node rebuild needed)
try {
  self.importScripts('/sw-config.js')
  const cfg = self.__CE25_FIREBASE_CONFIG__
  if (cfg?.enabled && cfg.firebaseConfig?.apiKey && cfg.firebaseConfig?.projectId) {
    const app = initializeApp(cfg.firebaseConfig)
    const messaging = getMessaging(app)

    onBackgroundMessage(messaging, async (payload) => {
      const data = payload?.data || {}
      const title = data.title || "CE'25 Routine"
      const body = data.body || 'New update published.'
      const targetUrl = data.url || '/notices'
      const tag = data.tag || 'ce25-notice'

      const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      const hasFocused = clients.some((c) => c.focused && c.visibilityState === 'visible')

      // Always show an interactive, non-silent OS notification popup
      await self.registration.showNotification(title, {
        body,
        icon: '/icons/icon-192.png',
        badge: '/icons/icon-192.png',
        tag,
        renotify: true,
        silent: false,
        requireInteraction: true,
        vibrate: [200, 100, 200],
        data: { url: targetUrl, notice_id: data.notice_id },
      } as NotificationOptions)

      // Notify open tabs so they refresh immediately, show toast, and play alert sound
      for (const client of clients) {
        client.postMessage({ type: 'PUSH_RECEIVED', data, shownBySw: true, hasFocused })
      }
    })
  }
} catch (err) {
  // Firebase config unavailable or offline — PWA precaching still works normally
}

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const targetUrl = event.notification.data?.url || '/notices'
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clients) => {
      for (const client of clients) {
        if ('focus' in client) {
          client.focus()
          client.navigate?.(targetUrl)
          return
        }
      }
      return self.clients.openWindow(targetUrl)
    })
  )
})
