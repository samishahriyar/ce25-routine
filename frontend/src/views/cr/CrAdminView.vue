<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { Check, Copy, Download, Link2, Plus, Power, RefreshCw, Trash2, X } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { SectionCode, UserInfo } from '@/types'
import { appState, showToast, syncAllForViewingSection } from '@/stores/app'
import ConfirmDialog from '@/components/ConfirmDialog.vue'

interface MagicLinkPayload {
  username: string
  path: string
  expires_at: string
  expires_in_seconds: number
  ttl_minutes?: number
  detail: string
}

const EXPIRY_PRESETS = [
  { label: '5 min', minutes: 5 },
  { label: '15 min', minutes: 15 },
  { label: '30 min', minutes: 30 },
  { label: '1 hr', minutes: 60 },
  { label: '6 hr', minutes: 360 },
  { label: '12 hr', minutes: 720 },
  { label: '24 hr', minutes: 1440 },
]

interface VisitStats {
  unique_devices: number
  total_sessions: number
  daily_hits: number
  total_hits: number
}

const termStartDate = ref('')
const crUsers = ref<UserInfo[]>([])
const visitStats = ref<VisitStats | null>(null)
const activityLogCount = ref<number | null>(null)
const error = ref('')
const nowMs = ref(Date.now())
let timerId: number | null = null

// Temporary login link modal (configurable expiry: 1 min – 24 hrs)
const linkModalOpen = ref(false)
const linkTarget = ref<UserInfo | null>(null)
const linkUrl = ref('')
const linkExpiresAt = ref<string | null>(null)
const linkTtlMinutes = ref<number>(5)
const linkBusy = ref(false)
const linkError = ref('')
const linkCopied = ref(false)

// Create new CR slot modal (no password set by superuser)
const createModalOpen = ref(false)
const newUsername = ref('')
const newSection = ref<SectionCode>('A')
const newSubsection = ref<number>(1)
const newLinkTtlMinutes = ref<number>(5)
const createError = ref('')
const createBusy = ref(false)

// Delete CR confirmation
const deleteTarget = ref<UserInfo | null>(null)
const deleteBusy = ref(false)

// Clear Activity Log confirmation
const clearLogConfirmOpen = ref(false)
const clearLogBusy = ref(false)

async function loadAdmin() {
  if (!appState.user?.is_superuser) return
  try {
    const [sRes, uRes, vRes, aRes] = await Promise.all([
      apiFetch<{ term_start_date: string | null }>('/admin/settings/'),
      apiFetch<UserInfo[]>('/admin/cr-users/'),
      apiFetch<VisitStats>('/admin/stats/'),
      apiFetch<{ count: number }>('/activity-log/?page_size=1'),
    ])
    termStartDate.value = sRes.data?.term_start_date || ''
    crUsers.value = uRes.data || []
    visitStats.value = vRes.data || null
    activityLogCount.value = typeof aRes.data?.count === 'number' ? aRes.data.count : null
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
  newLinkTtlMinutes.value = linkTtlMinutes.value
  createError.value = ''
  createModalOpen.value = true
}

function showLinkModal(user: UserInfo, magicLink: MagicLinkPayload) {
  linkTarget.value = user
  linkUrl.value = `${window.location.origin}${magicLink.path}`
  linkExpiresAt.value = magicLink.expires_at
  if (magicLink.ttl_minutes) linkTtlMinutes.value = magicLink.ttl_minutes
  linkError.value = ''
  linkCopied.value = false
  linkBusy.value = false
  nowMs.value = Date.now()
  linkModalOpen.value = true
}

function openLinkModal(u: UserInfo) {
  linkTarget.value = u
  linkUrl.value = ''
  linkExpiresAt.value = null
  linkError.value = ''
  linkCopied.value = false
  linkBusy.value = false
  linkModalOpen.value = true
}

function validateTtl(minutes: number): string | null {
  if (!Number.isInteger(minutes) || minutes < 1 || minutes > 1440) {
    return 'Expiry time must be a whole number between 1 and 1440 minutes (24 hours).'
  }
  return null
}

async function submitCreateCr() {
  createError.value = ''
  const ttlErr = validateTtl(Number(newLinkTtlMinutes.value))
  if (ttlErr) {
    createError.value = ttlErr
    return
  }
  createBusy.value = true
  try {
    const res = await apiFetch<UserInfo & { magic_link?: MagicLinkPayload }>('/admin/cr-users/', {
      method: 'POST',
      body: {
        username: newUsername.value.trim(),
        section_code: newSection.value,
        subsection: newSubsection.value,
        expires_in_minutes: Number(newLinkTtlMinutes.value),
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

async function confirmDeleteCr() {
  if (!deleteTarget.value || deleteBusy.value) return
  const target = deleteTarget.value
  error.value = ''
  deleteBusy.value = true
  try {
    const res = await apiFetch<{ detail: string }>(`/admin/cr-users/${target.id}/`, {
      method: 'DELETE',
    })
    if (linkTarget.value?.id === target.id) {
      linkModalOpen.value = false
      linkTarget.value = null
      linkUrl.value = ''
      linkExpiresAt.value = null
    }
    deleteTarget.value = null
    showToast(res.data?.detail || `Deleted ${target.username}.`, 'success')
    await loadAdmin()
  } catch (err: any) {
    deleteTarget.value = null
    error.value = err?.message || 'Could not delete CR account.'
  } finally {
    deleteBusy.value = false
  }
}

function formatRemaining(expiresAt: string | null | undefined): string {
  if (!expiresAt) return ''
  const secs = Math.floor((new Date(expiresAt).getTime() - nowMs.value) / 1000)
  if (secs <= 0) return ''
  const h = Math.floor(secs / 3600)
  const m = Math.floor((secs % 3600) / 60)
  const s = secs % 60
  if (h > 0) {
    return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  }
  return `${m}:${String(s).padStart(2, '0')}`
}

async function generateMagicLink(u: UserInfo) {
  linkError.value = ''
  const ttl = Number(linkTtlMinutes.value)
  const ttlErr = validateTtl(ttl)
  if (ttlErr) {
    linkError.value = ttlErr
    return
  }
  linkTarget.value = u
  linkUrl.value = ''
  linkExpiresAt.value = null
  linkCopied.value = false
  linkBusy.value = true
  linkModalOpen.value = true
  try {
    const res = await apiFetch<MagicLinkPayload>(`/admin/cr-users/${u.id}/magic-link/`, {
      method: 'POST',
      body: { expires_in_minutes: ttl },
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

async function confirmClearLog() {
  if (clearLogBusy.value) return
  clearLogBusy.value = true
  error.value = ''
  try {
    const res = await apiFetch<{ ok: boolean; deleted: number }>('/admin/activity-log/clear/', {
      method: 'DELETE',
    })
    clearLogConfirmOpen.value = false
    const deleted = res.data?.deleted ?? 0
    activityLogCount.value = 0
    showToast(deleted === 1 ? 'Cleared 1 log entry.' : `Cleared ${deleted} log entries.`, 'success')
  } catch (err: any) {
    clearLogConfirmOpen.value = false
    error.value = err?.message || 'Could not clear activity log.'
  } finally {
    clearLogBusy.value = false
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

    <!-- Anonymous unique device visit stats -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <div class="row-wrap" style="justify-content: space-between; margin-bottom: 10px">
        <div>
          <h2 style="margin: 0; font-size: 16px">Site Visitors</h2>
          <p class="muted" style="margin: 2px 0 0; font-size: 12.5px">
            Anonymous device counts (SHA-256 hashes) and aggregated student page hits stored in the main database.
          </p>
        </div>
        <button type="button" class="sheet-btn sheet-btn-sm" @click="loadAdmin">
          <RefreshCw :size="14" /> Refresh
        </button>
      </div>
      <div class="stats-grid">
        <div class="stat-tile">
          <span class="stat-label">Unique Devices</span>
          <strong class="stat-value">{{ visitStats ? visitStats.unique_devices : '—' }}</strong>
        </div>
        <div class="stat-tile">
          <span class="stat-label">Total Sessions</span>
          <strong class="stat-value">{{ visitStats ? visitStats.total_sessions : '—' }}</strong>
        </div>
        <div class="stat-tile">
          <span class="stat-label">Total Daily Hits</span>
          <strong class="stat-value">{{ visitStats ? visitStats.daily_hits : '—' }}</strong>
        </div>
        <div class="stat-tile">
          <span class="stat-label">Total Hits (Since Deployment)</span>
          <strong class="stat-value">{{ visitStats ? visitStats.total_hits : '—' }}</strong>
        </div>
      </div>
    </div>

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

    <!-- Activity Log Maintenance -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <div class="row-wrap" style="justify-content: space-between">
        <div>
          <h2 style="margin: 0 0 4px; font-size: 16px">Activity Log</h2>
          <p class="muted" style="margin: 0; font-size: 13px">
            Permanently remove all activity log entries and undo history (routines, CTs, notices, and accounts are kept).
            <template v-if="activityLogCount !== null">
              Currently <strong>{{ activityLogCount }}</strong> {{ activityLogCount === 1 ? 'entry' : 'entries' }}.
            </template>
          </p>
        </div>
        <button
          type="button"
          class="sheet-btn sheet-btn-danger"
          :disabled="clearLogBusy || activityLogCount === 0"
          @click="clearLogConfirmOpen = true"
        >
          <Trash2 :size="15" /> {{ clearLogBusy ? 'Clearing...' : 'Clear Log' }}
        </button>
      </div>
    </div>

    <!-- CR Accounts -->
    <div class="sheet-card">
      <div class="row-wrap" style="justify-content: space-between; margin-bottom: 10px">
        <div>
          <h2 style="margin: 0; font-size: 16px">CR Accounts</h2>
          <p class="muted" style="margin: 2px 0 0; font-size: 12.5px">
            Generate a temporary login link (1 minute to 24 hours) so each CR can sign in and set their own username and password. Passwords are stored as one-way salted hashes (<code>pbkdf2_sha256</code>) and cannot be viewed or decrypted.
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
              :title="u.is_active ? 'Generate a temporary login link (up to 24 hours)' : 'Activate account first'"
              @click="openLinkModal(u)"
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
            <button
              type="button"
              class="sheet-btn sheet-btn-sm sheet-btn-danger"
              title="Permanently delete this CR account and credentials"
              @click="deleteTarget = u"
            >
              <Trash2 :size="14" /> Delete
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Temporary Login Link Modal (configurable 1 min – 24 hrs) -->
    <div v-if="linkModalOpen && linkTarget" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="linkModalOpen = false">
      <div class="modal-panel" style="max-width: 520px">
        <div class="modal-header">
          <h3>Temporary Login Link — {{ linkTarget.subsection_label || linkTarget.username }}</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" aria-label="Close" @click="linkModalOpen = false"><X :size="16" /></button>
        </div>

        <div v-if="linkError" class="banner banner-error" role="alert">{{ linkError }}</div>

        <div class="field-group">
          <label class="field-label" for="magic-link-ttl">Link Expiry (1 min – 24 hrs)</label>
          <div class="row-wrap" style="gap: 6px; margin-bottom: 6px">
            <button
              v-for="p in EXPIRY_PRESETS"
              :key="p.minutes"
              type="button"
              class="sheet-btn sheet-btn-sm"
              :class="{ 'sheet-btn-primary': Number(linkTtlMinutes) === p.minutes }"
              @click="linkTtlMinutes = p.minutes"
            >
              {{ p.label }}
            </button>
          </div>
          <div class="row-wrap" style="gap: 8px">
            <input
              id="magic-link-ttl"
              v-model.number="linkTtlMinutes"
              type="number"
              min="1"
              max="1440"
              step="1"
              class="sheet-input"
              style="max-width: 140px"
            />
            <span class="muted" style="font-size: 13px">minutes (max 1440 = 24 hours)</span>
          </div>
        </div>

        <div v-if="linkBusy" class="muted" style="padding: 8px 0">Generating login link...</div>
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
            :class="{ 'sheet-btn-primary': !linkUrl }"
            :disabled="linkBusy || !linkTarget.is_active"
            @click="generateMagicLink(linkTarget)"
          >
            <RefreshCw :size="14" /> {{ linkUrl ? 'Generate New Link' : 'Generate Link' }}
          </button>
          <button type="button" class="sheet-btn" @click="linkModalOpen = false">Done</button>
        </div>
      </div>
    </div>

    <!-- Add CR Modal (creates slot + immediately generates login link; no password set by admin) -->
    <div v-if="createModalOpen" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="createModalOpen = false">
      <form class="modal-panel" style="max-width: 460px" @submit.prevent="submitCreateCr">
        <div class="modal-header">
          <h3>Create CR Account</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" aria-label="Close" @click="createModalOpen = false"><X :size="16" /></button>
        </div>
        <p class="muted" style="margin: 0 0 12px; font-size: 13px">
          No password is set here. Right after creating the slot, a temporary login link is generated so the CR sets their own private username and password.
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
        <div class="field-group">
          <label class="field-label" for="new-cr-ttl">Onboarding Link Expiry (minutes, 1 – 1440)</label>
          <div class="row-wrap" style="gap: 6px; margin-bottom: 6px">
            <button
              v-for="p in EXPIRY_PRESETS"
              :key="`new-${p.minutes}`"
              type="button"
              class="sheet-btn sheet-btn-sm"
              :class="{ 'sheet-btn-primary': Number(newLinkTtlMinutes) === p.minutes }"
              @click="newLinkTtlMinutes = p.minutes"
            >
              {{ p.label }}
            </button>
          </div>
          <input
            id="new-cr-ttl"
            v-model.number="newLinkTtlMinutes"
            type="number"
            min="1"
            max="1440"
            step="1"
            class="sheet-input"
            style="max-width: 160px"
            required
          />
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="createModalOpen = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-primary" :disabled="createBusy">
            {{ createBusy ? 'Creating...' : 'Create & Generate Link' }}
          </button>
        </div>
      </form>
    </div>
    <!-- Delete CR confirmation dialog -->
    <ConfirmDialog
      v-if="deleteTarget"
      :title="`Delete CR Account — ${deleteTarget.username}`"
      :message="`Permanently delete '${deleteTarget.username}'${deleteTarget.subsection_label ? ` (${deleteTarget.subsection_label})` : ''} and its password & temporary links? Existing routines, CTs, notices, and activity logs will be kept, and this CR will be signed out immediately.`"
      confirm-label="Delete CR"
      :danger="true"
      @confirm="confirmDeleteCr"
      @cancel="deleteTarget = null"
    />

    <!-- Clear Activity Log confirmation dialog -->
    <ConfirmDialog
      v-if="clearLogConfirmOpen"
      title="Clear Activity Log?"
      :message="`Permanently delete ${activityLogCount ?? 'all'} activity log ${activityLogCount === 1 ? 'entry' : 'entries'}? This removes undo/restore history and cannot be undone. Existing routines, CTs, notices, and accounts will not be affected.`"
      confirm-label="Clear Log"
      :danger="true"
      @confirm="confirmClearLog"
      @cancel="clearLogConfirmOpen = false"
    />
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

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

@media (min-width: 640px) {
  .stats-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

.stat-tile {
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--bg);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 2px;
}

.stat-label {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
}

.stat-value {
  font-size: 24px;
  line-height: 1.15;
  letter-spacing: -0.02em;
}
</style>
