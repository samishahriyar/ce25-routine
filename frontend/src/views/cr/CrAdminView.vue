<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { Check, Copy, Download, Link2, Plus, Power, RefreshCw, X } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { SectionCode, UserInfo } from '@/types'
import { appState, showToast, syncAllForViewingSection } from '@/stores/app'

interface MagicLinkPayload {
  username: string
  path: string
  expires_at: string
  expires_in_seconds: number
  detail: string
}

const termStartDate = ref('')
const crUsers = ref<UserInfo[]>([])
const error = ref('')
const nowMs = ref(Date.now())
let timerId: number | null = null

// Temporary 5-minute login link modal
const linkModalOpen = ref(false)
const linkTarget = ref<UserInfo | null>(null)
const linkUrl = ref('')
const linkExpiresAt = ref<string | null>(null)
const linkBusy = ref(false)
const linkError = ref('')
const linkCopied = ref(false)

// Create new CR slot modal (no password set by superuser)
const createModalOpen = ref(false)
const newUsername = ref('')
const newSection = ref<SectionCode>('A')
const newSubsection = ref<number>(1)
const createError = ref('')
const createBusy = ref(false)

async function loadAdmin() {
  if (!appState.user?.is_superuser) return
  try {
    const [sRes, uRes] = await Promise.all([
      apiFetch<{ term_start_date: string | null }>('/admin/settings/'),
      apiFetch<UserInfo[]>('/admin/cr-users/'),
    ])
    termStartDate.value = sRes.data?.term_start_date || ''
    crUsers.value = uRes.data || []
  } catch (err: any) {
    error.value = err?.message || 'Could not load admin settings.'
  }
}

async function saveTermStart() {
  error.value = ''
  try {
    await apiFetch('/admin/settings/', {
      method: 'PATCH',
      body: { term_start_date: termStartDate.value || null },
    })
    showToast('Term start date saved.', 'success')
    syncAllForViewingSection(true)
  } catch (err: any) {
    error.value = err?.message || 'Could not save term start date.'
  }
}

function openCreateModal() {
  newUsername.value = ''
  newSection.value = 'A'
  newSubsection.value = 1
  createError.value = ''
  createModalOpen.value = true
}

function showLinkModal(user: UserInfo, magicLink: MagicLinkPayload) {
  linkTarget.value = user
  linkUrl.value = `${window.location.origin}${magicLink.path}`
  linkExpiresAt.value = magicLink.expires_at
  linkError.value = ''
  linkCopied.value = false
  linkBusy.value = false
  nowMs.value = Date.now()
  linkModalOpen.value = true
}

async function submitCreateCr() {
  createError.value = ''
  createBusy.value = true
  try {
    const res = await apiFetch<UserInfo & { magic_link?: MagicLinkPayload }>('/admin/cr-users/', {
      method: 'POST',
      body: {
        username: newUsername.value.trim(),
        section_code: newSection.value,
        subsection: newSubsection.value,
      },
    })
    const created = res.data
    createModalOpen.value = false
    showToast(`Created CR slot ${created?.username || newUsername.value.trim()}.`, 'success')
    await loadAdmin()
    if (created && created.magic_link) {
      showLinkModal(created, created.magic_link)
    }
  } catch (err: any) {
    createError.value = err?.message || 'Could not create CR account.'
  } finally {
    createBusy.value = false
  }
}

async function toggleActive(u: UserInfo) {
  try {
    await apiFetch(`/admin/cr-users/${u.id}/toggle-active/`, { method: 'POST' })
    showToast(`Updated ${u.username}.`, 'info')
    await loadAdmin()
  } catch (err: any) {
    error.value = err?.message || 'Could not update account.'
  }
}

function formatRemaining(expiresAt: string | null | undefined): string {
  if (!expiresAt) return ''
  const secs = Math.floor((new Date(expiresAt).getTime() - nowMs.value) / 1000)
  if (secs <= 0) return ''
  const m = Math.floor(secs / 60)
  const s = secs % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

async function generateMagicLink(u: UserInfo) {
  linkTarget.value = u
  linkUrl.value = ''
  linkExpiresAt.value = null
  linkError.value = ''
  linkCopied.value = false
  linkBusy.value = true
  linkModalOpen.value = true
  try {
    const res = await apiFetch<MagicLinkPayload>(`/admin/cr-users/${u.id}/magic-link/`, {
      method: 'POST',
    })
    if (res.data) {
      showLinkModal(u, res.data)
    }
    await loadAdmin()
  } catch (err: any) {
    linkError.value = err?.message || 'Could not generate login link.'
  } finally {
    linkBusy.value = false
  }
}

async function revokeMagicLink(u: UserInfo, closeModal = false) {
  error.value = ''
  linkError.value = ''
  try {
    const res = await apiFetch<{ detail: string }>(`/admin/cr-users/${u.id}/magic-link/`, {
      method: 'DELETE',
    })
    showToast(res.data?.detail || 'Login link revoked.', 'info')
    if (linkTarget.value?.id === u.id) {
      linkUrl.value = ''
      linkExpiresAt.value = null
      if (closeModal) linkModalOpen.value = false
    }
    await loadAdmin()
  } catch (err: any) {
    const msg = err?.message || 'Could not revoke login link.'
    if (linkModalOpen.value) linkError.value = msg
    else error.value = msg
  }
}

async function copyLink() {
  if (!linkUrl.value) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(linkUrl.value)
    } else {
      const ta = document.createElement('textarea')
      ta.value = linkUrl.value
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
    }
    linkCopied.value = true
    showToast('Temporary login link copied.', 'success')
    window.setTimeout(() => {
      linkCopied.value = false
    }, 2500)
  } catch {
    linkError.value = 'Could not copy automatically. Select the URL and copy it manually.'
  }
}

onMounted(() => {
  loadAdmin()
  timerId = window.setInterval(() => {
    nowMs.value = Date.now()
  }, 1000)
})

onUnmounted(() => {
  if (timerId !== null) {
    window.clearInterval(timerId)
    timerId = null
  }
})
</script>

<template>
  <div v-if="!appState.user?.is_superuser" class="banner banner-error">Superuser access required.</div>
  <div v-else>
    <div v-if="error" class="banner banner-error">{{ error }}</div>

    <!-- Term start date -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <h2 style="margin: 0 0 8px; font-size: 16px">Term Start Date</h2>
      <p class="muted" style="margin: 0 0 10px; font-size: 13px">
        Before this date, "This week" automatically clamps to Week 1 of the term.
      </p>
      <div class="row-wrap">
        <input v-model="termStartDate" type="date" class="sheet-input" style="max-width: 220px" />
        <button type="button" class="sheet-btn sheet-btn-primary" @click="saveTermStart">Save</button>
        <button type="button" class="sheet-btn" @click="termStartDate = ''; saveTermStart()">Clear</button>
      </div>
    </div>

    <!-- Portable Backup -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <div class="row-wrap" style="justify-content: space-between">
        <div>
          <h2 style="margin: 0 0 4px; font-size: 16px">Backup</h2>
          <p class="muted" style="margin: 0; font-size: 13px">Download a ZIP archive of the database and all uploaded media files.</p>
        </div>
        <a href="/api/v1/admin/backup/" class="sheet-btn sheet-btn-primary" download>
          <Download :size="15" /> Download backup
        </a>
      </div>
    </div>

    <!-- CR Accounts -->
    <div class="sheet-card">
      <div class="row-wrap" style="justify-content: space-between; margin-bottom: 10px">
        <div>
          <h2 style="margin: 0; font-size: 16px">CR Accounts</h2>
          <p class="muted" style="margin: 2px 0 0; font-size: 12.5px">
            Generate a 5-minute temporary login link so each CR can sign in and set their own username and password. Passwords are stored as one-way salted hashes (<code>pbkdf2_sha256</code>) and cannot be viewed or decrypted.
          </p>
        </div>
        <button type="button" class="sheet-btn sheet-btn-primary sheet-btn-sm" @click="openCreateModal">
          <Plus :size="14" /> Add CR
        </button>
      </div>

      <div v-if="crUsers.length === 0" class="muted">No CR accounts yet. Tap "Add CR" to create one.</div>
      <div v-else class="acct-list">
        <div v-for="u in crUsers" :key="u.id" class="acct-row row-wrap">
          <div>
            <strong>{{ u.username }}</strong>
            <span v-if="u.subsection_label" class="badge" style="margin-left: 6px">{{ u.subsection_label }}</span>
            <span class="badge" :class="u.is_active ? 'badge-added' : 'badge-cancelled'" style="margin-left: 4px">
              {{ u.is_active ? 'Active' : 'Inactive' }}
            </span>
            <span v-if="formatRemaining(u.active_link_expires_at)" class="badge badge-accent" style="margin-left: 4px">
              Link {{ formatRemaining(u.active_link_expires_at) }}
            </span>
          </div>
          <div class="row-wrap">
            <button
              type="button"
              class="sheet-btn sheet-btn-sm"
              :disabled="!u.is_active"
              :title="u.is_active ? 'Generate a 5-minute temporary login link' : 'Activate account first'"
              @click="generateMagicLink(u)"
            >
              <Link2 :size="14" /> Login Link
            </button>
            <button
              v-if="formatRemaining(u.active_link_expires_at)"
              type="button"
              class="sheet-btn sheet-btn-sm sheet-btn-danger"
              @click="revokeMagicLink(u)"
            >
              Revoke Link
            </button>
            <button type="button" class="sheet-btn sheet-btn-sm" :class="u.is_active ? 'sheet-btn-danger' : 'sheet-btn-success'" @click="toggleActive(u)">
              <Power :size="14" /> {{ u.is_active ? 'Deactivate' : 'Activate' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Temporary 5-minute Login Link Modal -->
    <div v-if="linkModalOpen && linkTarget" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="linkModalOpen = false">
      <div class="modal-panel" style="max-width: 520px">
        <div class="modal-header">
          <h3>Temporary Login Link — {{ linkTarget.subsection_label || linkTarget.username }}</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" aria-label="Close" @click="linkModalOpen = false"><X :size="16" /></button>
        </div>

        <div v-if="linkError" class="banner banner-error" role="alert">{{ linkError }}</div>
        <div v-else-if="linkBusy" class="muted" style="padding: 8px 0">Generating 5-minute login link...</div>
        <template v-else-if="linkUrl">
          <div class="banner banner-accent" style="margin-bottom: 10px">
            <span v-if="formatRemaining(linkExpiresAt)">
              Expires in <strong>{{ formatRemaining(linkExpiresAt) }}</strong> · single-use
            </span>
            <span v-else style="color: var(--cancelled)"><strong>Link expired.</strong> Generate a new one below.</span>
          </div>

          <div class="field-group">
            <label class="field-label" for="magic-link-url">One-time access URL for {{ linkTarget.username }}</label>
            <div class="row-wrap" style="flex-wrap: nowrap">
              <input
                id="magic-link-url"
                :value="linkUrl"
                class="sheet-input"
                readonly
                @focus="($event.target as HTMLInputElement)?.select()"
              />
              <button
                type="button"
                class="sheet-btn sheet-btn-primary sheet-btn-sm"
                :disabled="!formatRemaining(linkExpiresAt)"
                @click="copyLink"
              >
                <Check v-if="linkCopied" :size="15" />
                <Copy v-else :size="15" />
                {{ linkCopied ? 'Copied' : 'Copy' }}
              </button>
            </div>
          </div>

          <p class="muted" style="margin: 0 0 12px; font-size: 12.5px">
            Share privately (not in a group chat). When opened, the CR signs in automatically and sets their own username and password without the old one. Generating a new link replaces any previous unused link, and you can generate new links anytime when CRs change.
          </p>
        </template>

        <div class="row-wrap" style="justify-content: flex-end">
          <button
            v-if="linkUrl && formatRemaining(linkExpiresAt)"
            type="button"
            class="sheet-btn sheet-btn-danger sheet-btn-sm"
            @click="revokeMagicLink(linkTarget, true)"
          >
            Revoke Link
          </button>
          <button
            type="button"
            class="sheet-btn sheet-btn-sm"
            :disabled="linkBusy || !linkTarget.is_active"
            @click="generateMagicLink(linkTarget)"
          >
            <RefreshCw :size="14" /> Generate New Link
          </button>
          <button type="button" class="sheet-btn" @click="linkModalOpen = false">Done</button>
        </div>
      </div>
    </div>

    <!-- Add CR Modal (creates slot + immediately generates 5-min login link; no password set by admin) -->
    <div v-if="createModalOpen" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="createModalOpen = false">
      <form class="modal-panel" style="max-width: 460px" @submit.prevent="submitCreateCr">
        <div class="modal-header">
          <h3>Create CR Account</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" aria-label="Close" @click="createModalOpen = false"><X :size="16" /></button>
        </div>
        <p class="muted" style="margin: 0 0 12px; font-size: 13px">
          No password is set here. Right after creating the slot, a 5-minute login link is generated so the CR sets their own private username and password.
        </p>
        <div v-if="createError" class="banner banner-error" role="alert">{{ createError }}</div>
        <div class="row-wrap">
          <div class="field-group" style="flex: 1">
            <label class="field-label">Section</label>
            <select v-model="newSection" class="sheet-select">
              <option value="A">Section A</option>
              <option value="B">Section B</option>
              <option value="C">Section C</option>
            </select>
          </div>
          <div class="field-group" style="flex: 1">
            <label class="field-label">Subsection</label>
            <select v-model.number="newSubsection" class="sheet-select">
              <option :value="1">Subsection 1</option>
              <option :value="2">Subsection 2</option>
            </select>
          </div>
        </div>
        <div class="field-group">
          <label class="field-label" for="new-cr-user">Initial Username / Label</label>
          <input id="new-cr-user" v-model="newUsername" class="sheet-input" placeholder="e.g. cr_a1" autocomplete="off" required />
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="createModalOpen = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-primary" :disabled="createBusy">
            {{ createBusy ? 'Creating...' : 'Create & Generate Link' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<style scoped>
.acct-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.acct-row {
  justify-content: space-between;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
</style>
