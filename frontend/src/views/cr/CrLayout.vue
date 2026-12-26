<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { ArrowLeft, Eye, EyeOff, KeyRound, LogOut, AlertTriangle } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { SectionCode, UserInfo } from '@/types'
import { appState, loadAuthMe, showToast } from '@/stores/app'
import { crState, initCrSection, loadCrData, setCrEditingSection } from '@/stores/cr'

const route = useRoute()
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

const isEditingOtherSection = computed(() => {
  const own = appState.user?.section_code
  return Boolean(own && own !== crState.editingSection)
})

const tabs = computed(() => {
  const items = [
    { to: '/cr/routine', label: 'Routine' },
    { to: '/cr/changes', label: 'Changes' },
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
  const user = await loadAuthMe()
  if (user) {
    initCrSection()
    if (appState.allowCredentialReset) {
      openCredentialsOrPasswordModal()
    }
    await loadCrData()
  }
})
</script>

<template>
  <section class="cr-shell">
    <!-- Top bar -->
    <div class="cr-topbar">
      <div class="row-wrap">
        <RouterLink to="/" class="sheet-btn sheet-btn-sm">
          <ArrowLeft :size="15" /> Student View
        </RouterLink>
        <div>
          <strong style="font-size: 16px">CE'25 CR Panel</strong>
          <span v-if="appState.user" class="muted" style="margin-left: 8px; font-size: 13px">
            {{ appState.user.username }}
            <template v-if="appState.user.subsection_label">({{ appState.user.subsection_label }})</template>
            <template v-else-if="appState.user.is_superuser">(Superuser)</template>
          </span>
        </div>
      </div>

      <div v-if="appState.user" class="row-wrap">
        <button type="button" class="sheet-btn sheet-btn-sm" @click="openCredentialsOrPasswordModal">
          <KeyRound :size="14" /> {{ appState.allowCredentialReset ? 'Set Credentials' : 'Password' }}
        </button>
        <button type="button" class="sheet-btn sheet-btn-sm" @click="submitLogout">
          <LogOut :size="14" /> Log out
        </button>
      </div>
    </div>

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
      <div class="section-bar row-wrap">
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
      <div v-if="isEditingOtherSection" class="banner banner-warning" role="alert">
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

      <nav class="cr-tabs" aria-label="CR Panel sections">
        <RouterLink
          v-for="t in tabs"
          :key="t.to"
          :to="t.to"
          class="tab-btn cr-tab"
          :class="{ active: route.path === t.to }"
        >
          {{ t.label }}
        </RouterLink>
      </nav>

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
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  margin-bottom: 10px;
}

.login-box {
  max-width: 420px;
  margin: 28px auto;
}

.tb-kicker {
  display: block;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.section-bar {
  margin-bottom: 10px;
  padding: 8px 12px;
  background: var(--surface);
  border: 1px solid var(--border);
}

.cr-tabs {
  display: flex;
  overflow-x: auto;
  gap: 2px;
  border-bottom: 1px solid var(--border-strong);
  margin-bottom: 12px;
  -webkit-overflow-scrolling: touch;
}

.cr-tab {
  display: inline-flex;
  align-items: center;
  white-space: nowrap;
  text-decoration: none;
}
</style>
