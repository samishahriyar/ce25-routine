<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import {
  CalendarDays,
  ClipboardList,
  Bell,
  Settings,
  Shield,
  HelpCircle,
  WifiOff,
  Menu,
  Sun,
  Moon,
  X,
} from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import {
  appState,
  dhakaClock,
  dismissToast,
  startTour,
  toggleTheme,
  unreadNoticesCount,
} from '@/stores/app'
import { formatDhakaDateTime } from '@/utils/time'
import FirstVisitModal from '@/components/FirstVisitModal.vue'
import SiteTour from '@/components/SiteTour.vue'

const route = useRoute()
const isCrRoute = computed(() => Boolean(route.meta.isCr))
const activeTab = computed(() => route.meta.tab || '')
const lastUpdatedText = computed(() => formatDhakaDateTime(appState.lastUpdated))

const menuOpen = ref(false)

function closeMenu() {
  menuOpen.value = false
}

function handleStartTour() {
  closeMenu()
  startTour()
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && menuOpen.value) closeMenu()
}

function getOrCreateVisitorId(): string {
  const key = 'ce25_visitor_id'
  try {
    const existing = localStorage.getItem(key)
    if (existing && /^[A-Za-z0-9_-]{16,128}$/.test(existing)) return existing
    let id = ''
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      id = crypto.randomUUID()
    } else if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
      const bytes = new Uint8Array(16)
      crypto.getRandomValues(bytes)
      id = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
    } else {
      id = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 14)}`
    }
    localStorage.setItem(key, id)
    return id
  } catch {
    return ''
  }
}

let sessionSentForDate = ''

function recordPageHit() {
  if (isCrRoute.value || route.path.startsWith('/cr') || !navigator.onLine) return
  const today = dhakaClock.value.dateStr
  const sessionKey = `ce25_visit_logged_${today}`
  let isSession = sessionSentForDate !== today
  if (isSession) {
    try {
      if (sessionStorage.getItem(sessionKey) === '1') {
        isSession = false
        sessionSentForDate = today
      }
    } catch {
      // ignore storage errors
    }
  }
  const visitorId = getOrCreateVisitorId()
  if (!visitorId) return
  if (isSession) sessionSentForDate = today
  apiFetch('/analytics/visit/', {
    method: 'POST',
    body: { visitor_id: visitorId, is_session: isSession },
  })
    .then(() => {
      if (isSession) {
        try {
          sessionStorage.setItem(sessionKey, '1')
        } catch {
          // ignore storage errors
        }
      }
    })
    .catch(() => {
      if (isSession && sessionSentForDate === today) sessionSentForDate = ''
      // Non-critical analytics; never interrupt offline or student usage
    })
}

watch(
  () => route.path,
  () => {
    menuOpen.value = false
    if (!isCrRoute.value) recordPageHit()
  }
)

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  recordPageHit()
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="app-shell">
    <!-- Offline banner -->
    <div v-if="!appState.online" class="offline-banner banner banner-warning" role="status">
      <span class="row-wrap">
        <WifiOff :size="15" />
        <span>Offline. Last updated {{ lastUpdatedText }}.</span>
      </span>
    </div>

    <!-- Collapsible Student Navbar (single clean top bar + hamburger drawer) -->
    <header v-if="!isCrRoute" class="top-nav no-print" aria-label="Primary navigation">
      <div class="top-nav-inner">
        <RouterLink to="/" class="brand-mark" @click="closeMenu">
          <img src="/icons/icon.svg" alt="" width="28" height="28" class="brand-icon" />
          <span class="brand-text">
            <strong>CE'25 Routine</strong>
            <small>BUET Civil Engg.</small>
          </span>
        </RouterLink>

        <div class="nav-actions">
          <button
            type="button"
            class="icon-btn"
            :title="appState.isDark ? 'Switch to light mode' : 'Switch to dark mode'"
            :aria-label="appState.isDark ? 'Switch to light mode' : 'Switch to dark mode'"
            @click="toggleTheme"
          >
            <Sun v-if="appState.isDark" :size="18" />
            <Moon v-else :size="18" />
          </button>
          <button
            type="button"
            class="icon-btn menu-btn"
            data-tour="nav-menu"
            :aria-expanded="menuOpen"
            aria-controls="student-nav-drawer"
            :aria-label="menuOpen ? 'Close navigation menu' : 'Open navigation menu'"
            @click="menuOpen = !menuOpen"
          >
            <X v-if="menuOpen" :size="20" />
            <Menu v-else :size="20" />
            <span v-if="!menuOpen && unreadNoticesCount > 0" class="menu-dot" aria-hidden="true"></span>
          </button>
        </div>
      </div>

      <!-- Collapsible drawer -->
      <nav
        v-if="menuOpen"
        id="student-nav-drawer"
        class="nav-drawer"
        aria-label="Student menu"
      >
        <div class="nav-drawer-inner">
          <RouterLink to="/" class="drawer-link" :class="{ active: activeTab === 'routine' }" @click="closeMenu">
            <CalendarDays :size="17" />
            <span>Routine</span>
          </RouterLink>
          <RouterLink to="/cts" class="drawer-link" data-tour="nav-cts" :class="{ active: activeTab === 'cts' }" @click="closeMenu">
            <ClipboardList :size="17" />
            <span>CTs</span>
          </RouterLink>
          <RouterLink to="/notices" class="drawer-link" data-tour="nav-notices" :class="{ active: activeTab === 'notices' }" @click="closeMenu">
            <Bell :size="17" />
            <span>Notices</span>
            <span v-if="unreadNoticesCount > 0" class="nav-badge" :aria-label="`${unreadNoticesCount} unread notices`">
              {{ unreadNoticesCount }}
            </span>
          </RouterLink>
          <RouterLink to="/settings" class="drawer-link" data-tour="nav-settings" :class="{ active: activeTab === 'settings' }" @click="closeMenu">
            <Settings :size="17" />
            <span>Settings</span>
          </RouterLink>

          <div class="drawer-divider" aria-hidden="true"></div>

          <button type="button" class="drawer-link drawer-btn" @click="handleStartTour">
            <HelpCircle :size="17" />
            <span>Take site tour</span>
          </button>
          <RouterLink to="/cr" class="drawer-link drawer-cr" data-tour="nav-cr" @click="closeMenu">
            <Shield :size="17" />
            <span>CR Panel</span>
          </RouterLink>
        </div>
      </nav>
    </header>

    <!-- Backdrop for closing collapsible student drawer -->
    <div v-if="!isCrRoute && menuOpen" class="nav-backdrop no-print" @click="closeMenu"></div>

    <main class="main-content">
      <RouterView />
    </main>

    <!-- Required credit footer on EVERY page (student views + CR panel) -->
    <footer class="app-footer">
      Made by Sami (2504037) with the help of Antigravity.
    </footer>

    <!-- First-visit section/subsection picker (never shown on /cr) -->
    <FirstVisitModal v-if="!appState.setupDone && !isCrRoute" />

    <!-- Responsive interactive site tour (never shown on /cr) -->
    <SiteTour v-if="appState.setupDone && !isCrRoute" />

    <!-- Toast notifications -->
    <div class="toast-region no-print" aria-live="polite" aria-atomic="true">
      <div
        v-for="t in appState.toasts"
        :key="t.id"
        class="toast-item"
        :class="`toast-${t.kind}`"
        role="status"
      >
        <span>{{ t.text }}</span>
        <button type="button" class="toast-close" aria-label="Dismiss notification" @click="dismissToast(t.id)">
          <X :size="16" />
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.offline-banner {
  margin: 0;
  border-radius: 0;
  border-left: 0;
  border-right: 0;
  border-top: 0;
}

.top-nav {
  background: var(--bg);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 200;
}

.top-nav-inner {
  max-width: 1360px;
  margin: 0 auto;
  padding: 0 14px;
  min-height: 54px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

@media (min-width: 768px) {
  .top-nav-inner {
    padding: 0 24px;
  }
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--text);
  text-decoration: none;
  min-height: 44px;
}

.brand-icon {
  border-radius: 6px;
  flex-shrink: 0;
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.1;
}

.brand-text strong {
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: -0.015em;
}

.brand-text small {
  font-size: 11px;
  color: var(--text-muted);
}

.nav-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.icon-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 40px;
  min-height: 40px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: transparent;
  color: var(--text);
  cursor: pointer;
  transition: background-color 0.14s ease, border-color 0.14s ease;
}

.icon-btn:hover {
  background: var(--btn-hover);
  border-color: var(--border-strong);
}

.menu-dot {
  position: absolute;
  top: 7px;
  right: 7px;
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: var(--accent);
}

.nav-drawer {
  position: absolute;
  left: 0;
  right: 0;
  top: 100%;
  background: var(--surface);
  border-bottom: 1px solid var(--border-strong);
  box-shadow: var(--shadow-popover);
  z-index: 201;
}

.nav-drawer-inner {
  max-width: 1360px;
  margin: 0 auto;
  padding: 10px 14px 14px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

@media (min-width: 768px) {
  .nav-drawer-inner {
    padding: 10px 24px 14px;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 6px;
    align-items: center;
  }
  .drawer-divider {
    display: none;
  }
}

.drawer-link {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text);
  font: inherit;
  font-size: 14px;
  font-weight: 500;
  text-decoration: none;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.14s ease, border-color 0.14s ease;
}

.drawer-link:hover {
  background: var(--btn-hover);
  text-decoration: none;
}

.drawer-link.active {
  background: var(--ink);
  color: var(--ink-text);
  font-weight: 600;
}

.drawer-link.active .nav-badge {
  background: var(--ink-text);
  color: var(--ink);
}

.drawer-cr {
  border-color: var(--border-strong);
}

.drawer-divider {
  height: 1px;
  background: var(--border);
  margin: 6px 0;
}

.nav-backdrop {
  position: fixed;
  inset: 0;
  z-index: 150;
  background: rgba(15, 14, 13, 0.25);
}

.nav-badge {
  margin-left: auto;
  background: var(--ink);
  color: var(--ink-text);
  border-radius: 999px;
  padding: 0 7px;
  font-size: 11px;
  font-weight: 700;
  line-height: 1.5;
}

.toast-region {
  position: fixed;
  right: 12px;
  bottom: 16px;
  z-index: 1000;
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-width: min(380px, calc(100vw - 24px));
}

.toast-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-left-width: 3px;
  border-radius: 8px;
  box-shadow: var(--shadow-popover);
  font-size: 13.5px;
}

.toast-info { border-left-color: var(--accent); }
.toast-success { border-left-color: var(--added); }
.toast-error { border-left-color: var(--cancelled); }
.toast-warning { border-left-color: var(--warning); }

.toast-close {
  border: 0;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  min-width: 32px;
  min-height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
</style>
