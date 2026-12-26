<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import {
  CalendarDays,
  ClipboardList,
  Bell,
  Settings,
  Shield,
  HelpCircle,
  WifiOff,
  X,
} from 'lucide-vue-next'
import {
  appState,
  dismissToast,
  startTour,
  unreadNoticesCount,
} from '@/stores/app'
import { formatDhakaDateTime } from '@/utils/time'
import FirstVisitModal from '@/components/FirstVisitModal.vue'
import SiteTour from '@/components/SiteTour.vue'

const route = useRoute()
const isCrRoute = computed(() => Boolean(route.meta.isCr))
const activeTab = computed(() => route.meta.tab || '')
const lastUpdatedText = computed(() => formatDhakaDateTime(appState.lastUpdated))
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

    <!-- Desktop / Tablet top navigation -->
    <header v-if="!isCrRoute" class="top-nav no-print" aria-label="Primary navigation">
      <div class="top-nav-inner">
        <RouterLink to="/" class="brand-mark">
          <img src="/icons/icon.svg" alt="" width="28" height="28" class="brand-icon" />
          <span class="brand-text">
            <strong>CE'25 Routine</strong>
            <small>BUET Civil Engg.</small>
          </span>
        </RouterLink>

        <nav class="desktop-links">
          <RouterLink to="/" class="nav-link" :class="{ active: activeTab === 'routine' }">
            <CalendarDays :size="16" /> Routine
          </RouterLink>
          <RouterLink to="/cts" class="nav-link" data-tour="nav-cts" :class="{ active: activeTab === 'cts' }">
            <ClipboardList :size="16" /> CTs
          </RouterLink>
          <RouterLink to="/notices" class="nav-link" data-tour="nav-notices" :class="{ active: activeTab === 'notices' }">
            <Bell :size="16" /> Notices
            <span v-if="unreadNoticesCount > 0" class="nav-badge" :aria-label="`${unreadNoticesCount} unread notices`">
              {{ unreadNoticesCount }}
            </span>
          </RouterLink>
          <RouterLink to="/settings" class="nav-link" data-tour="nav-settings" :class="{ active: activeTab === 'settings' }">
            <Settings :size="16" /> Settings
          </RouterLink>
          <button type="button" class="nav-tour-btn" title="Take site tour" aria-label="Take site tour" @click="startTour">
            <HelpCircle :size="16" /> Tour
          </button>
          <RouterLink to="/cr" class="nav-link nav-cr" data-tour="nav-cr">
            <Shield :size="16" /> CR Panel
          </RouterLink>
        </nav>

        <button type="button" class="mobile-tour-btn" title="Take site tour" aria-label="Take site tour" @click="startTour">
          <HelpCircle :size="18" />
        </button>
      </div>
    </header>

    <main class="main-content">
      <RouterView />
    </main>

    <!-- Required credit footer on EVERY page (student views + CR panel) -->
    <footer class="app-footer">
      Made by Sami (2504037) with the help of Antigravity.
    </footer>

    <!-- Phone bottom navigation -->
    <nav v-if="!isCrRoute" class="bottom-nav no-print" aria-label="Mobile navigation">
      <RouterLink to="/" class="bottom-link" :class="{ active: activeTab === 'routine' }">
        <CalendarDays :size="20" />
        <span>Routine</span>
      </RouterLink>
      <RouterLink to="/cts" class="bottom-link" data-tour="nav-cts" :class="{ active: activeTab === 'cts' }">
        <ClipboardList :size="20" />
        <span>CTs</span>
      </RouterLink>
      <RouterLink to="/notices" class="bottom-link" data-tour="nav-notices" :class="{ active: activeTab === 'notices' }">
        <span class="bottom-icon-wrap">
          <Bell :size="20" />
          <span v-if="unreadNoticesCount > 0" class="bottom-badge">{{ unreadNoticesCount }}</span>
        </span>
        <span>Notices</span>
      </RouterLink>
      <RouterLink to="/settings" class="bottom-link" data-tour="nav-settings" :class="{ active: activeTab === 'settings' }">
        <Settings :size="20" />
        <span>Settings</span>
      </RouterLink>
    </nav>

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
.update-banner,
.offline-banner {
  margin: 0;
  border-radius: 0;
  border-left: 0;
  border-right: 0;
  border-top: 0;
}

.top-nav {
  background: var(--surface);
  border-bottom: 1px solid var(--border-strong);
  box-shadow: var(--shadow-card);
  position: sticky;
  top: 0;
  z-index: 100;
}

.top-nav-inner {
  max-width: 1360px;
  margin: 0 auto;
  padding: 0 12px;
  min-height: 54px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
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
  border-radius: 3px;
  flex-shrink: 0;
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.1;
}

.brand-text strong {
  font-size: 15px;
  letter-spacing: 0.01em;
}

.brand-text small {
  font-size: 11px;
  color: var(--text-muted);
}

.desktop-links {
  display: none;
  align-items: center;
  gap: 4px;
}

@media (min-width: 768px) {
  .desktop-links {
    display: flex;
  }
}

.nav-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 44px;
  padding: 0 12px;
  color: var(--text-muted);
  font-weight: 500;
  font-size: 14px;
  border-bottom: 2px solid transparent;
  text-decoration: none;
}

.nav-link:hover {
  color: var(--text);
  background: var(--surface-subtle);
  text-decoration: none;
}

.nav-link.active {
  color: var(--accent);
  border-bottom-color: var(--accent);
  font-weight: 600;
}

.nav-cr {
  margin-left: 6px;
  border: 1px solid var(--btn-border);
  border-radius: var(--radius);
  background: var(--btn-bg);
  color: var(--text);
  box-shadow: var(--shadow-btn);
  min-height: 36px;
}

.nav-cr:hover {
  background: var(--btn-hover);
}

.nav-tour-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 36px;
  padding: 0 10px;
  margin-left: 4px;
  border: 1px solid var(--btn-border);
  border-radius: var(--radius);
  background: var(--btn-bg);
  color: var(--text);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  box-shadow: var(--shadow-btn);
}

.nav-tour-btn:hover {
  color: var(--accent);
  border-color: var(--accent);
  background: var(--accent-bg);
}

.mobile-tour-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 44px;
  min-height: 44px;
  border: 1px solid var(--btn-border);
  border-radius: var(--radius);
  background: var(--btn-bg);
  color: var(--text);
  box-shadow: var(--shadow-btn);
  cursor: pointer;
}

.mobile-tour-btn:hover {
  color: var(--accent);
  background: var(--surface-subtle);
}

@media (min-width: 768px) {
  .mobile-tour-btn {
    display: none;
  }
}

.nav-badge {
  background: var(--accent);
  color: var(--accent-text);
  border-radius: 10px;
  padding: 0 6px;
  font-size: 11px;
  font-weight: 700;
  line-height: 1.5;
}

.bottom-nav {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 200;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  background: var(--surface);
  border-top: 1px solid var(--border-strong);
  padding-bottom: env(safe-area-inset-bottom);
}

@media (min-width: 768px) {
  .bottom-nav {
    display: none;
  }
}

.bottom-link {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 58px;
  gap: 2px;
  color: var(--text-muted);
  font-size: 11.5px;
  font-weight: 500;
  text-decoration: none;
  border-top: 2px solid transparent;
}

.bottom-link.active {
  color: var(--accent);
  border-top-color: var(--accent);
  font-weight: 600;
}

.bottom-icon-wrap {
  position: relative;
  display: inline-flex;
}

.bottom-badge {
  position: absolute;
  top: -5px;
  right: -10px;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 8px;
  background: var(--accent);
  color: var(--accent-text);
  font-size: 10px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.toast-region {
  position: fixed;
  right: 12px;
  bottom: 72px;
  z-index: 1000;
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-width: min(380px, calc(100vw - 24px));
}

@media (min-width: 768px) {
  .toast-region {
    bottom: 16px;
  }
}

.toast-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-left-width: 4px;
  border-radius: var(--radius);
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
