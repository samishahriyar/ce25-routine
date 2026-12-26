<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import {
  AlertTriangle,
  ArrowLeft,
  Eye,
  EyeOff,
  KeyRound,
  LogOut,
  Menu,
  Moon,
  Sun,
  X,
} from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { SectionCode, UserInfo } from '@/types'
import { appState, loadAuthMe, showToast, toggleTheme } from '@/stores/app'
import { crState, initCrSection, loadCrData, setCrEditingSection } from '@/stores/cr'

const route = useRoute()
const crMenuOpen = ref(false)

function closeCrMenu() {
  crMenuOpen.value = false
}

function onCrKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && crMenuOpen.value) closeCrMenu()
}

watch(
  () => route.fullPath,
  () => {
    crMenuOpen.value = false
  }
)

const loginUser = ref('')
const loginPass = ref('')
const authBusy = ref(false)
const authError = ref('')

// Normal change password modal
const showPwModal = ref(false)
const curPw = ref('')
const newPw = ref('')
const newPw2 = ref('')
const pwError = ref('')
const pwBusy = ref(false)

// Temporary-link credential setup modal (no old password required)
const showMagicSetupModal = ref(false)
const magicUsername = ref('')
const magicPw = ref('')
const magicPw2 = ref('')
const showMagicPw = ref(false)
const magicError = ref('')
const magicBusy = ref(false)

function openCredentialsOrPasswordModal() {
  if (appState.allowCredentialReset) {
    magicUsername.value = appState.user?.username || ''
    magicPw.value = ''
    magicPw2.value = ''
    showMagicPw.value = false
    magicError.value = ''
    showMagicSetupModal.value = true
  } else {
    pwError.value = ''
    showPwModal.value = true
  }
}

const showSectionBar = computed(() => route.name === 'cr-routine' || route.name === 'cr-changes')

const isEditingOtherSection = computed(() => {
  const own = appState.user?.section_code
  return Boolean(own && own !== crState.editingSection)
})

const tabs = computed(() => {
  const items = [
    { to: '/cr/routine', label: 'Routine' },
    { to: '/cr/changes', label: 'Cancel/Reschedule' },
    { to: '/cr/cts', label: 'CTs' },
    { to: '/cr/notices', label: 'Notices' },
    { to: '/cr/courses', label: 'Courses' },
    { to: '/cr/free-slots', label: 'Free Slots' },
    { to: '/cr/activity', label: 'Activity Log' },
  ]
  if (appState.user?.is_superuser) {
    items.push({ to: '/cr/admin', label: 'Admin' })
  }
  return items
})

// One-time dismissible password-change suggestion prompt (cached in localStorage per CR user)
const showPwSuggestModal = ref(false)

function pwPromptStorageKey(userId: number): string {
  return `ce25_pw_prompt_dismissed_${userId}`
}

function isPwPromptDismissed(userId: number): boolean {
  try {
    return localStorage.getItem(pwPromptStorageKey(userId)) === '1'
  } catch {
    return false
  }
}

function markPwPromptDismissed(userId: number | undefined) {
  if (!userId) return
  try {
    localStorage.setItem(pwPromptStorageKey(userId), '1')
  } catch {
    // ignore storage errors
  }
}

function maybeSuggestPasswordChange(user: UserInfo | null) {
  if (!user || user.is_superuser || appState.allowCredentialReset) return
  if (!isPwPromptDismissed(user.id)) {
    showPwSuggestModal.value = true
  }
}

function dismissPwSuggest() {
  markPwPromptDismissed(appState.user?.id)
  showPwSuggestModal.value = false
}

function acceptPwSuggest() {
  markPwPromptDismissed(appState.user?.id)
  showPwSuggestModal.value = false
  openCredentialsOrPasswordModal()
}

async function submitLogin() {
  authError.value = ''
  authBusy.value = true
  try {
    const res = await apiFetch<{
      authenticated: boolean
      user: UserInfo
      allow_credential_reset?: boolean
    }>('/auth/login/', {
      method: 'POST',
      body: { username: loginUser.value.trim(), password: loginPass.value },
    })
    appState.user = res.data?.user || null
    appState.allowCredentialReset = Boolean(res.data?.allow_credential_reset)
    loginPass.value = ''
    initCrSection()
    maybeSuggestPasswordChange(appState.user)
    await loadCrData()
  } catch (err: any) {
    authError.value = err?.message || 'Login failed.'
  } finally {
    authBusy.value = false
  }
}

async function submitLogout() {
  await apiFetch('/auth/logout/', { method: 'POST' }).catch(() => {})
  appState.user = null
  appState.allowCredentialReset = false
  showMagicSetupModal.value = false
  showPwSuggestModal.value = false
  showToast('Logged out.', 'info')
}

async function submitMagicCredentials() {
  magicError.value = ''
  if (magicPw.value && magicPw.value !== magicPw2.value) {
    magicError.value = 'New passwords do not match.'
    return
  }
  const payload: Record<string, string> = {}
  const trimmedUser = magicUsername.value.trim()
  if (!trimmedUser) {
    magicError.value = 'Username cannot be empty.'
    return
  }
  if (trimmedUser !== appState.user?.username) {
    payload.username = trimmedUser
  }
  if (magicPw.value) {
    payload.new_password = magicPw.value
  }
  if (!Object.keys(payload).length) {
    magicError.value = 'Change your username or enter a new password.'
    return
  }
  magicBusy.value = true
  try {
    const res = await apiFetch<{
      detail: string
      user: UserInfo
      allow_credential_reset: boolean
    }>('/auth/set-credentials/', {
      method: 'POST',
      body: payload,
    })
    appState.user = res.data?.user || appState.user
    appState.allowCredentialReset = Boolean(res.data?.allow_credential_reset)
    if (payload.new_password) markPwPromptDismissed(appState.user?.id)
    magicPw.value = ''
    magicPw2.value = ''
    showMagicSetupModal.value = false
    showToast(res.data?.detail || 'Credentials updated.', 'success', 5500)
  } catch (err: any) {
    magicError.value = err?.message || 'Could not update credentials.'
  } finally {
    magicBusy.value = false
  }
}

async function submitPasswordChange() {
  pwError.value = ''
  if (newPw.value !== newPw2.value) {
    pwError.value = 'New passwords do not match.'
    return
  }
  pwBusy.value = true
  try {
    const res = await apiFetch<{ user: UserInfo }>('/auth/change-password/', {
      method: 'POST',
      body: { current_password: curPw.value, new_password: newPw.value },
    })
    appState.user = res.data?.user || appState.user
    markPwPromptDismissed(appState.user?.id)
    curPw.value = ''
    newPw.value = ''
    newPw2.value = ''
    showPwModal.value = false
    showToast('Password updated.', 'success')
    await loadCrData()
  } catch (err: any) {
    pwError.value = err?.message || 'Could not change password.'
  } finally {
    pwBusy.value = false
  }
}

onMounted(async () => {
  window.addEventListener('keydown', onCrKeydown)
  const user = await loadAuthMe()
  if (user) {
    initCrSection()
    if (appState.allowCredentialReset) {
      openCredentialsOrPasswordModal()
    } else {
      maybeSuggestPasswordChange(user)
    }
    await loadCrData()
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onCrKeydown)
})
</script>

<template>
  <section class="cr-shell">
    <!-- Collapsible CR Top Navbar -->
    <header class="cr-topbar" aria-label="CR Panel navigation">
      <div class="cr-topbar-row">
        <div class="cr-brand">
          <strong>CE'25 CR Panel</strong>
          <small v-if="appState.user" class="muted">
            {{ appState.user.username }}
            <template v-if="appState.user.subsection_label">({{ appState.user.subsection_label }})</template>
            <template v-else-if="appState.user.is_superuser">(Superuser)</template>
          </small>
        </div>

        <div class="cr-nav-actions">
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
            class="icon-btn"
            :aria-expanded="crMenuOpen"
            aria-controls="cr-nav-drawer"
            :aria-label="crMenuOpen ? 'Close CR menu' : 'Open CR menu'"
            @click="crMenuOpen = !crMenuOpen"
          >
            <X v-if="crMenuOpen" :size="20" />
            <Menu v-else :size="20" />
          </button>
        </div>
      </div>

      <!-- Collapsible CR drawer -->
      <nav v-if="crMenuOpen" id="cr-nav-drawer" class="cr-drawer" aria-label="CR Panel menu">
        <div class="cr-drawer-inner">
          <RouterLink to="/" class="drawer-link" @click="closeCrMenu">
            <ArrowLeft :size="16" />
            <span>Student View</span>
          </RouterLink>

          <template v-if="appState.user">
            <div class="drawer-divider" aria-hidden="true"></div>
            <RouterLink
              v-for="t in tabs"
              :key="t.to"
              :to="t.to"
              class="drawer-link"
              :class="{ active: route.path === t.to }"
              @click="closeCrMenu"
            >
              <span>{{ t.label }}</span>
            </RouterLink>
            <div class="drawer-divider" aria-hidden="true"></div>
            <button type="button" class="drawer-link" @click="closeCrMenu(); openCredentialsOrPasswordModal()">
              <KeyRound :size="16" />
              <span>{{ appState.allowCredentialReset ? 'Set Credentials' : 'Password' }}</span>
            </button>
            <button type="button" class="drawer-link drawer-danger" @click="closeCrMenu(); submitLogout()">
              <LogOut :size="16" />
              <span>Log out</span>
            </button>
          </template>
        </div>
      </nav>
    </header>

    <div v-if="crMenuOpen" class="cr-nav-backdrop" @click="closeCrMenu"></div>

    <!-- Loading auth -->
    <div v-if="!appState.authLoaded" class="empty-state">Checking session...</div>

    <!-- Login screen -->
    <form v-else-if="!appState.user" class="sheet-card login-box" @submit.prevent="submitLogin">
      <span class="tb-kicker">AUTHENTICATION</span>
      <h1 style="margin: 2px 0 12px; font-size: 20px">CR Panel Login</h1>
      <div v-if="authError" class="banner banner-error">{{ authError }}</div>
      <div class="field-group">
        <label class="field-label" for="cr-username">Username</label>
        <input id="cr-username" v-model="loginUser" class="sheet-input" autocomplete="username" required />
      </div>
      <div class="field-group">
        <label class="field-label" for="cr-password">Password</label>
        <input id="cr-password" v-model="loginPass" type="password" class="sheet-input" autocomplete="current-password" required />
      </div>
      <button type="submit" class="sheet-btn sheet-btn-primary" style="width: 100%" :disabled="authBusy">
        {{ authBusy ? 'Signing in...' : 'Sign in' }}
      </button>
    </form>

    <!-- Authenticated CR workspace -->
    <template v-else>
      <div v-if="showSectionBar" class="section-bar row-wrap">
        <span class="field-label" style="margin: 0">Editing Section:</span>
        <button
          v-for="sec in (['A', 'B', 'C'] as SectionCode[])"
          :key="sec"
          type="button"
          class="sheet-btn sheet-btn-sm"
          :class="{ 'sheet-btn-primary': crState.editingSection === sec }"
          @click="setCrEditingSection(sec)"
        >
          Section {{ sec }}
        </button>
      </div>

      <!-- Temporary link credential reset banner -->
      <div v-if="appState.allowCredentialReset" class="banner banner-accent" role="status">
        <span>
          <strong>Temporary link sign-in active:</strong> you can set a new username and password without entering the old password.
        </span>
        <button type="button" class="sheet-btn sheet-btn-primary sheet-btn-sm" @click="openCredentialsOrPasswordModal">
          <KeyRound :size="14" /> Set Credentials
        </button>
      </div>

      <!-- Clear cross-section warning banner per spec Section 4 -->
      <div v-if="showSectionBar && isEditingOtherSection" class="banner banner-warning" role="alert">
        <span class="row-wrap">
          <AlertTriangle :size="16" />
          <strong>You are editing Section {{ crState.editingSection }}</strong>
          <span>(your account is Section {{ appState.user.section_code }}).</span>
        </span>
        <button
          type="button"
          class="sheet-btn sheet-btn-sm"
          @click="setCrEditingSection(appState.user!.section_code!)"
        >
          Back to Section {{ appState.user.section_code }}
        </button>
      </div>

      <RouterView />
    </template>

    <!-- Temporary-link credential setup modal (no old password required) -->
    <div v-if="showMagicSetupModal" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="showMagicSetupModal = false">
      <form class="modal-panel" style="max-width: 460px" @submit.prevent="submitMagicCredentials">
        <div class="modal-header">
          <h3>Set Your Username &amp; Password</h3>
        </div>
        <p class="muted" style="margin: 0 0 12px; font-size: 13px">
          You signed in with a temporary admin link, so you do not need the old password. Changing your password automatically signs out other devices.
        </p>
        <div v-if="magicError" class="banner banner-error" role="alert">{{ magicError }}</div>
        <div class="field-group">
          <label class="field-label" for="magic-user">Username</label>
          <input id="magic-user" v-model="magicUsername" class="sheet-input" autocomplete="username" required />
        </div>
        <div class="field-group">
          <label class="field-label" for="magic-pw">New password (leave blank to keep current)</label>
          <div class="row-wrap" style="flex-wrap: nowrap">
            <input
              id="magic-pw"
              v-model="magicPw"
              :type="showMagicPw ? 'text' : 'password'"
              class="sheet-input"
              minlength="8"
              autocomplete="new-password"
              placeholder="Min 8 characters"
            />
            <button
              type="button"
              class="sheet-btn sheet-btn-sm"
              :aria-label="showMagicPw ? 'Hide password' : 'Show password'"
              @click="showMagicPw = !showMagicPw"
            >
              <EyeOff v-if="showMagicPw" :size="15" />
              <Eye v-else :size="15" />
            </button>
          </div>
        </div>
        <div v-if="magicPw" class="field-group">
          <label class="field-label" for="magic-pw2">Confirm new password</label>
          <input
            id="magic-pw2"
            v-model="magicPw2"
            :type="showMagicPw ? 'text' : 'password'"
            class="sheet-input"
            minlength="8"
            autocomplete="new-password"
            required
          />
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="showMagicSetupModal = false">Skip for now</button>
          <button type="submit" class="sheet-btn sheet-btn-primary" :disabled="magicBusy">
            {{ magicBusy ? 'Saving...' : 'Save Credentials' }}
          </button>
        </div>
      </form>
    </div>

    <!-- One-time dismissible password suggestion modal (saved in localStorage cache) -->
    <div v-if="showPwSuggestModal" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="dismissPwSuggest">
      <div class="modal-panel" style="max-width: 440px">
        <div class="modal-header">
          <h3>Change default password?</h3>
        </div>
        <p class="muted" style="margin: 0 0 16px; font-size: 13.5px">
          You are encouraged to replace the default password with your own private one. You can dismiss this and change it anytime from the <strong>Password</strong> button in the top bar.
        </p>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="dismissPwSuggest">Not now</button>
          <button type="button" class="sheet-btn sheet-btn-primary" @click="acceptPwSuggest">Change Password</button>
        </div>
      </div>
    </div>

    <!-- Optional Change Password modal -->
    <div v-if="showPwModal" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="showPwModal = false">
      <form class="modal-panel" style="max-width: 440px" @submit.prevent="submitPasswordChange">
        <div class="modal-header">
          <h3>Change Password</h3>
        </div>
        <div v-if="pwError" class="banner banner-error">{{ pwError }}</div>
        <div class="field-group">
          <label class="field-label" for="pw-cur">Current password</label>
          <input id="pw-cur" v-model="curPw" type="password" class="sheet-input" required />
        </div>
        <div class="field-group">
          <label class="field-label" for="pw-new">New password</label>
          <input id="pw-new" v-model="newPw" type="password" class="sheet-input" minlength="8" required />
        </div>
        <div class="field-group">
          <label class="field-label" for="pw-new2">Confirm new password</label>
          <input id="pw-new2" v-model="newPw2" type="password" class="sheet-input" minlength="8" required />
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="showPwModal = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-primary" :disabled="pwBusy">
            {{ pwBusy ? 'Saving...' : 'Save Password' }}
          </button>
        </div>
      </form>
    </div>
  </section>
</template>

<style scoped>
.cr-topbar {
  position: sticky;
  top: 0;
  z-index: 200;
  margin: -16px -14px 14px;
  padding: 0 14px;
  background: var(--bg);
  border-bottom: 1px solid var(--border);
}

@media (min-width: 768px) {
  .cr-topbar {
    margin: -22px -24px 16px;
    padding: 0 24px;
  }
}

.cr-topbar-row {
  min-height: 54px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.cr-brand {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
  min-width: 0;
}

.cr-brand strong {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.015em;
}

.cr-brand small {
  font-size: 11.5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cr-nav-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.icon-btn {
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

.cr-drawer {
  position: absolute;
  left: 0;
  right: 0;
  top: 100%;
  background: var(--surface);
  border-bottom: 1px solid var(--border-strong);
  box-shadow: var(--shadow-popover);
  z-index: 201;
}

.cr-drawer-inner {
  max-width: 1360px;
  margin: 0 auto;
  padding: 10px 14px 14px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

@media (min-width: 768px) {
  .cr-drawer-inner {
    padding: 10px 24px 14px;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 6px;
  }
  .drawer-divider {
    display: none;
  }
}

.drawer-link {
  display: inline-flex;
  align-items: center;
  gap: 9px;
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
  transition: background-color 0.14s ease;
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

.drawer-danger {
  color: var(--cancelled);
}

.drawer-divider {
  height: 1px;
  background: var(--border);
  margin: 6px 0;
}

.cr-nav-backdrop {
  position: fixed;
  inset: 0;
  z-index: 150;
  background: rgba(15, 14, 13, 0.25);
}

.login-box {
  max-width: 420px;
  margin: 28px auto;
}

.tb-kicker {
  display: block;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--text-muted);
}

.section-bar {
  margin-bottom: 12px;
  padding: 0 0 10px;
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--border);
}
</style>
