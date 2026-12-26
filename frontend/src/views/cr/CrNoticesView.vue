<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Bell, Paperclip, Pin, Plus, Trash2, X } from 'lucide-vue-next'
import { apiFetch, ApiError } from '@/api/client'
import type { NoticeRecord, PaginatedResponse, SectionCode } from '@/types'
import { showToast, syncAllForViewingSection } from '@/stores/app'
import { crState } from '@/stores/cr'
import { formatDhakaDateTime } from '@/utils/time'
import ConfirmDialog from '@/components/ConfirmDialog.vue'

const notices = ref<NoticeRecord[]>([])
const filterSections = ref<SectionCode[]>(['A', 'B', 'C'])
const filteredNotices = computed(() =>
  notices.value.filter((n) => n.target_sections.some((s) => filterSections.value.includes(s)))
)
const error = ref('')
const modalOpen = ref(false)
const editingId = ref<number | null>(null)
const editingVersion = ref(1)
const title = ref('')
const body = ref('')
const targetSections = ref<SectionCode[]>([crState.editingSection])
const pinned = ref(false)
const attachmentFile = ref<File | null>(null)
const existingAttachmentName = ref('')
const removeAttachment = ref(false)
const conflictData = ref<NoticeRecord | null>(null)
const saving = ref(false)

const deleteTarget = ref<NoticeRecord | null>(null)
const notifyTarget = ref<NoticeRecord | null>(null)
const notifying = ref(false)

async function loadNotices() {
  try {
    const res = await apiFetch<PaginatedResponse<NoticeRecord>>('/notices/?page_size=50')
    notices.value = res.data?.results || []
  } catch (err: any) {
    error.value = err?.message || 'Could not load notices.'
  }
}

function toggleFilterSec(s: SectionCode) {
  if (filterSections.value.includes(s)) filterSections.value = filterSections.value.filter((x) => x !== s)
  else filterSections.value = [...filterSections.value, s]
}

function toggleSec(s: SectionCode) {
  if (targetSections.value.includes(s)) targetSections.value = targetSections.value.filter((x) => x !== s)
  else targetSections.value = [...targetSections.value, s]
}

function openCreate() {
  editingId.value = null
  editingVersion.value = 1
  title.value = ''
  body.value = ''
  targetSections.value = [crState.editingSection]
  pinned.value = false
  attachmentFile.value = null
  existingAttachmentName.value = ''
  removeAttachment.value = false
  conflictData.value = null
  error.value = ''
  modalOpen.value = true
}

function openEdit(n: NoticeRecord) {
  editingId.value = n.id
  editingVersion.value = n.version
  title.value = n.title
  body.value = n.body
  targetSections.value = [...n.target_sections]
  pinned.value = n.pinned
  attachmentFile.value = null
  existingAttachmentName.value = n.attachment_original_name || ''
  removeAttachment.value = false
  conflictData.value = null
  error.value = ''
  modalOpen.value = true
}

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0] || null
  if (file && file.size > 5 * 1024 * 1024) {
    error.value = 'Attachment must be 5 MB or smaller.'
    input.value = ''
    attachmentFile.value = null
    return
  }
  attachmentFile.value = file
  removeAttachment.value = false
}

async function saveNotice() {
  error.value = ''
  if (!title.value.trim()) {
    error.value = 'Title is required.'
    return
  }
  if (!targetSections.value.length) {
    error.value = 'Select at least one target section.'
    return
  }
  saving.value = true
  try {
    let payload: any
    let isForm = false
    if (attachmentFile.value || removeAttachment.value) {
      isForm = true
      const fd = new FormData()
      fd.append('title', title.value.trim())
      fd.append('body', body.value.trim())
      fd.append('pinned', pinned.value ? 'true' : 'false')
      fd.append('version', String(editingVersion.value))
      for (const s of targetSections.value) fd.append('target_sections', s)
      if (attachmentFile.value) fd.append('attachment', attachmentFile.value)
      if (removeAttachment.value) fd.append('remove_attachment', 'true')
      payload = fd
    } else {
      payload = {
        title: title.value.trim(),
        body: body.value.trim(),
        target_sections: targetSections.value,
        pinned: pinned.value,
        version: editingVersion.value,
      }
    }

    const res = editingId.value
      ? await apiFetch<NoticeRecord>(`/notices/${editingId.value}/`, { method: 'PATCH', body: payload, isFormData: isForm })
      : await apiFetch<NoticeRecord>('/notices/', { method: 'POST', body: payload, isFormData: isForm })

    const saved = res.data as NoticeRecord
    const wasNew = !editingId.value
    modalOpen.value = false
    showToast('Notice saved. Push notification was NOT sent automatically.', 'success')
    await loadNotices()
    syncAllForViewingSection(false)
    if (wasNew) {
      // Offer Notify right after publishing
      notifyTarget.value = saved
    }
  } catch (err: any) {
    if (err instanceof ApiError && err.status === 409) {
      conflictData.value = err.data?.current || null
    }
    error.value = err?.message || 'Could not save notice.'
  } finally {
    saving.value = false
  }
}

async function confirmNotify() {
  if (!notifyTarget.value) return
  notifying.value = true
  error.value = ''
  try {
    const res = await apiFetch<any>(`/notices/${notifyTarget.value.id}/notify/`, { method: 'POST' })
    showToast(res.data?.detail || 'Notification sent!', 'success')
    notifyTarget.value = null
    await loadNotices()
    syncAllForViewingSection(false)
  } catch (err: any) {
    notifyTarget.value = null
    error.value = err?.message || 'Push failed. Notice is still saved safely.'
    showToast(error.value, 'error', 7000)
  } finally {
    notifying.value = false
  }
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  try {
    await apiFetch(`/notices/${deleteTarget.value.id}/`, {
      method: 'DELETE',
      body: { version: deleteTarget.value.version },
    })
    showToast('Notice deleted.', 'info')
    deleteTarget.value = null
    await loadNotices()
    syncAllForViewingSection(false)
  } catch (err: any) {
    deleteTarget.value = null
    error.value = err?.message || 'Could not delete notice.'
  }
}

onMounted(loadNotices)
</script>

<template>
  <div>
    <div class="row-wrap" style="justify-content: space-between; margin-bottom: 10px">
      <p class="muted" style="margin: 0; font-size: 13.5px">
        Publishing never sends a push by itself. Use the <strong>Notify</strong> button to alert subscribed students.
      </p>
      <button type="button" class="sheet-btn sheet-btn-primary sheet-btn-sm" @click="openCreate">
        <Plus :size="15" /> New Notice
      </button>
    </div>

    <div class="sheet-card filter-bar" style="margin-bottom: 12px">
      <div class="row-wrap" style="justify-content: space-between">
        <div class="row-wrap">
          <span class="field-label" style="margin: 0">Filter Sections:</span>
          <button
            v-for="s in (['A', 'B', 'C'] as SectionCode[])"
            :key="s"
            type="button"
            class="sheet-btn sheet-btn-sm"
            :class="{ 'sheet-btn-primary': filterSections.includes(s) }"
            :aria-pressed="filterSections.includes(s)"
            @click="toggleFilterSec(s)"
          >
            {{ s }}
          </button>
        </div>
        <button
          v-if="filterSections.length < 3"
          type="button"
          class="sheet-btn sheet-btn-sm"
          @click="filterSections = ['A', 'B', 'C']"
        >
          All
        </button>
      </div>
    </div>

    <div v-if="error && !modalOpen" class="banner banner-error">{{ error }}</div>

    <div v-if="notices.length === 0" class="empty-state">
      <h3>No notices yet</h3>
      <p style="margin: 0">Tap "New Notice" to post an announcement.</p>
    </div>

    <div v-else-if="filterSections.length === 0" class="empty-state">
      <h3>No sections selected</h3>
      <p style="margin: 0 0 10px">Select A, B, or C above to filter notices.</p>
      <button type="button" class="sheet-btn sheet-btn-sm" @click="filterSections = ['A', 'B', 'C']">Show All</button>
    </div>

    <div v-else-if="filteredNotices.length === 0" class="empty-state">
      <h3>No notices for selected section{{ filterSections.length === 1 ? '' : 's' }}</h3>
      <p style="margin: 0">None of the notices target Section {{ filterSections.join(', ') }}.</p>
    </div>

    <div v-else class="notice-admin-list">
      <div v-for="n in filteredNotices" :key="n.id" class="sheet-card">
        <div class="row-wrap" style="justify-content: space-between; align-items: flex-start">
          <div>
            <div class="row-wrap">
              <span v-if="n.pinned" class="badge badge-accent"><Pin :size="11" /> Pinned</span>
              <span v-for="s in n.target_sections" :key="s" class="badge">Sec {{ s }}</span>
              <span v-if="n.attachment_url" class="badge"><Paperclip :size="11" /> File</span>
            </div>
            <h3 style="margin: 6px 0 3px; font-size: 16px">{{ n.title }}</h3>
            <div class="muted" style="font-size: 12.5px">
              Posted {{ formatDhakaDateTime(n.created_at) }}
              <template v-if="n.last_notified_at">
                · <strong>Last notified:</strong> {{ formatDhakaDateTime(n.last_notified_at) }}
                <span v-if="n.last_notified_by_username">by {{ n.last_notified_by_username }}</span>
              </template>
              <template v-else> · Not notified yet</template>
            </div>
          </div>

          <div class="row-wrap">
            <button type="button" class="sheet-btn sheet-btn-success sheet-btn-sm" :disabled="n.notify_in_progress" @click="notifyTarget = n">
              <Bell :size="14" /> Notify
            </button>
            <button type="button" class="sheet-btn sheet-btn-sm" @click="openEdit(n)">Edit</button>
            <button type="button" class="sheet-btn sheet-btn-danger sheet-btn-sm" aria-label="Delete notice" @click="deleteTarget = n">
              <Trash2 :size="14" />
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Add/Edit Notice Modal -->
    <div v-if="modalOpen" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="modalOpen = false">
      <form class="modal-panel" @submit.prevent="saveNotice">
        <div class="modal-header">
          <h3>{{ editingId ? 'Edit Notice' : 'New Notice' }}</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" @click="modalOpen = false"><X :size="16" /></button>
        </div>
        <div v-if="error" class="banner banner-error">
          <span>{{ error }}</span>
          <button v-if="conflictData" type="button" class="sheet-btn sheet-btn-sm" @click="openEdit(conflictData!)">Load latest</button>
        </div>
        <div class="field-group">
          <label class="field-label">Title</label>
          <input v-model="title" class="sheet-input" maxlength="200" required />
        </div>
        <div class="field-group">
          <span class="field-label">Target Sections</span>
          <div class="row-wrap">
            <button
              v-for="s in (['A', 'B', 'C'] as SectionCode[])"
              :key="s"
              type="button"
              class="sheet-btn sheet-btn-sm"
              :class="{ 'sheet-btn-primary': targetSections.includes(s) }"
              @click="toggleSec(s)"
            >
              Section {{ s }}
            </button>
          </div>
        </div>
        <div class="field-group">
          <label class="field-label">Body (plain text; links auto-clickable)</label>
          <textarea v-model="body" class="sheet-textarea" style="min-height: 120px" />
        </div>
        <label class="row-wrap" style="margin-bottom: 12px; cursor: pointer">
          <input v-model="pinned" type="checkbox" /> Pin this notice at top
        </label>
        <div class="field-group">
          <label class="field-label">Attachment (PDF or image, max 5 MB)</label>
          <input type="file" accept=".pdf,image/jpeg,image/png,image/webp,image/gif" @change="onFileChange" />
          <div v-if="existingAttachmentName && !removeAttachment" class="row-wrap" style="margin-top: 4px">
            <span class="muted" style="font-size: 13px">Current: {{ existingAttachmentName }}</span>
            <button type="button" class="sheet-btn sheet-btn-sm" @click="removeAttachment = true">Remove file</button>
          </div>
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="modalOpen = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-primary" :disabled="saving">{{ saving ? 'Saving...' : 'Save Notice' }}</button>
        </div>
      </form>
    </div>

    <ConfirmDialog
      v-if="notifyTarget"
      title="Send push notification?"
      :message="`Send a push notification for '${notifyTarget.title}' to Section ${notifyTarget.target_sections.join(', ')}?${notifyTarget.last_notified_at ? ` (Already sent ${formatDhakaDateTime(notifyTarget.last_notified_at)})` : ''}`"
      :confirm-label="notifying ? 'Sending...' : 'Send Notify'"
      @cancel="notifyTarget = null"
      @confirm="confirmNotify"
    />

    <ConfirmDialog
      v-if="deleteTarget"
      title="Delete notice?"
      :message="`Delete '${deleteTarget.title}'? It can be restored from Activity Log.`"
      confirm-label="Delete"
      :danger="true"
      @cancel="deleteTarget = null"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.notice-admin-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
</style>
