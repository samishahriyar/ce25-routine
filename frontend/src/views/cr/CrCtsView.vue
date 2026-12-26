<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Plus, Trash2, X, Ban } from 'lucide-vue-next'
import { apiFetch, ApiError } from '@/api/client'
import type { CTRecord, SectionCode } from '@/types'
import { showToast, syncAllForViewingSection } from '@/stores/app'
import { crState } from '@/stores/cr'
import { formatShortDate, formatTime12h, getDhakaClock } from '@/utils/time'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import NoticePromptModal from '@/components/NoticePromptModal.vue'

const cts = ref<CTRecord[]>([])
const filterSections = ref<SectionCode[]>(['A', 'B', 'C'])
const filteredCts = computed(() =>
  cts.value.filter((ct) => ct.sections.some((s) => filterSections.value.includes(s)))
)
const error = ref('')
const modalOpen = ref(false)
const editingId = ref<number | null>(null)
const editingVersion = ref(1)
const courseId = ref<number | null>(null)
const sections = ref<SectionCode[]>([crState.editingSection])
const ctDate = ref(getDhakaClock().dateStr)
const ctTime = ref('09:00')
const durationMin = ref<string>('')
const room = ref('')
const syllabus = ref('')
const note = ref('')
const status = ref<'scheduled' | 'cancelled'>('scheduled')
const conflictData = ref<CTRecord | null>(null)
const saving = ref(false)

const deleteTarget = ref<CTRecord | null>(null)
const noticePrompt = ref<{ title: string; body: string; sections: SectionCode[] } | null>(null)

async function loadCts() {
  try {
    const res = await apiFetch<CTRecord[]>('/cts/?scope=all')
    cts.value = res.data || []
  } catch (err: any) {
    error.value = err?.message || 'Could not load CTs.'
  }
}

function toggleFilterSec(s: SectionCode) {
  if (filterSections.value.includes(s)) filterSections.value = filterSections.value.filter((x) => x !== s)
  else filterSections.value = [...filterSections.value, s]
}

function toggleSec(s: SectionCode) {
  if (sections.value.includes(s)) sections.value = sections.value.filter((x) => x !== s)
  else sections.value = [...sections.value, s]
}

function openCreate() {
  editingId.value = null
  editingVersion.value = 1
  courseId.value = crState.courses[0]?.id ?? null
  sections.value = [crState.editingSection]
  ctDate.value = getDhakaClock().dateStr
  ctTime.value = '09:00'
  durationMin.value = ''
  room.value = ''
  syllabus.value = ''
  note.value = ''
  status.value = 'scheduled'
  conflictData.value = null
  error.value = ''
  modalOpen.value = true
}

function openEdit(ct: CTRecord) {
  editingId.value = ct.id
  editingVersion.value = ct.version
  courseId.value = ct.course
  sections.value = [...ct.sections]
  ctDate.value = ct.date
  ctTime.value = ct.start_time
  durationMin.value = ct.duration_minutes ? String(ct.duration_minutes) : ''
  room.value = ct.room
  syllabus.value = ct.syllabus
  note.value = ct.note
  status.value = ct.status
  conflictData.value = null
  error.value = ''
  modalOpen.value = true
}

async function saveCt() {
  if (!courseId.value) {
    error.value = 'Select a course.'
    return
  }
  if (!sections.value.length) {
    error.value = 'Select at least one section.'
    return
  }
  error.value = ''
  saving.value = true
  const payload = {
    course: courseId.value,
    sections: sections.value,
    date: ctDate.value,
    start_time: ctTime.value,
    duration_minutes: durationMin.value ? Number(durationMin.value) : null,
    room: room.value.trim(),
    syllabus: syllabus.value.trim(),
    note: note.value.trim(),
    status: status.value,
    version: editingVersion.value,
  }
  try {
    const res = editingId.value
      ? await apiFetch<any>(`/cts/${editingId.value}/`, { method: 'PATCH', body: payload })
      : await apiFetch<any>('/cts/', { method: 'POST', body: payload })
    const saved = res.data as CTRecord & { warnings?: string[] }
    const warnings = saved.warnings || []
    showToast(
      warnings.length ? `CT saved with clash warning: ${warnings.join(' ')}` : 'CT saved.',
      warnings.length ? 'warning' : 'success',
      7000
    )
    modalOpen.value = false
    await loadCts()
    syncAllForViewingSection(false)
    const verb = saved.status === 'cancelled' ? 'CT Cancelled' : editingId.value ? 'CT Updated' : 'New CT'
    noticePrompt.value = {
      title: `${verb}: ${saved.course_code} (Sec ${saved.sections.join(', ')})`,
      body: `${saved.course_code} CT is ${saved.status === 'cancelled' ? 'CANCELLED' : 'scheduled'} on ${formatShortDate(saved.date)} (${saved.day_name}) at ${formatTime12h(saved.start_time, true)}${saved.room ? ` in Room ${saved.room}` : ''}.${saved.syllabus ? `\nSyllabus: ${saved.syllabus}` : ''}${saved.note ? `\nNote: ${saved.note}` : ''}`,
      sections: [...saved.sections],
    }
  } catch (err: any) {
    if (err instanceof ApiError && err.status === 409) {
      conflictData.value = err.data?.current || null
    }
    error.value = err?.message || 'Could not save CT.'
  } finally {
    saving.value = false
  }
}

async function quickCancel(ct: CTRecord) {
  try {
    const res = await apiFetch<CTRecord>(`/cts/${ct.id}/`, {
      method: 'PATCH',
      body: { status: 'cancelled', version: ct.version },
    })
    const saved = res.data as CTRecord
    showToast(`Cancelled ${ct.course_code} CT.`, 'info')
    await loadCts()
    syncAllForViewingSection(false)
    noticePrompt.value = {
      title: `CT Cancelled: ${saved.course_code} (Sec ${saved.sections.join(', ')})`,
      body: `${saved.course_code} CT originally on ${formatShortDate(saved.date)} at ${formatTime12h(saved.start_time, true)} has been cancelled.`,
      sections: [...saved.sections],
    }
  } catch (err: any) {
    error.value = err?.message || 'Could not cancel CT.'
  }
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  try {
    await apiFetch(`/cts/${deleteTarget.value.id}/`, {
      method: 'DELETE',
      body: { version: deleteTarget.value.version },
    })
    showToast('CT deleted.', 'info')
    deleteTarget.value = null
    await loadCts()
    syncAllForViewingSection(false)
  } catch (err: any) {
    deleteTarget.value = null
    error.value = err?.message || 'Could not delete CT.'
  }
}

onMounted(loadCts)
</script>

<template>
  <div>
    <div class="row-wrap" style="justify-content: space-between; margin-bottom: 10px">
      <p class="muted" style="margin: 0; font-size: 13.5px">One CT record can apply to 1, 2, or all 3 sections.</p>
      <button type="button" class="sheet-btn sheet-btn-primary sheet-btn-sm" @click="openCreate">
        <Plus :size="15" /> Add CT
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

    <div v-if="cts.length === 0" class="empty-state">
      <h3>No CTs yet</h3>
      <p style="margin: 0">Tap "Add CT" to schedule a class test.</p>
    </div>

    <div v-else-if="filterSections.length === 0" class="empty-state">
      <h3>No sections selected</h3>
      <p style="margin: 0 0 10px">Select A, B, or C above to filter CTs.</p>
      <button type="button" class="sheet-btn sheet-btn-sm" @click="filterSections = ['A', 'B', 'C']">Show All</button>
    </div>

    <div v-else-if="filteredCts.length === 0" class="empty-state">
      <h3>No CTs for selected section{{ filterSections.length === 1 ? '' : 's' }}</h3>
      <p style="margin: 0">None of the scheduled CTs match Section {{ filterSections.join(', ') }}.</p>
    </div>

    <div v-else class="ct-admin-list">
      <div v-for="ct in filteredCts" :key="ct.id" class="sheet-card row-wrap" style="justify-content: space-between">
        <div>
          <div class="row-wrap">
            <strong>{{ ct.course_code }}</strong>
            <span v-for="s in ct.sections" :key="s" class="badge">Sec {{ s }}</span>
            <span v-if="ct.status === 'cancelled'" class="badge badge-cancelled">Cancelled</span>
            <span v-else-if="ct.is_past" class="badge badge-finished">Past</span>
          </div>
          <div class="muted" style="font-size: 13px; margin-top: 3px">
            {{ ct.day_name }}, {{ formatShortDate(ct.date) }} · {{ formatTime12h(ct.start_time, true) }}
            <span v-if="ct.room"> · Room {{ ct.room }}</span>
          </div>
          <div v-if="ct.syllabus" style="font-size: 13px; margin-top: 3px">{{ ct.syllabus }}</div>
        </div>
        <div class="row-wrap">
          <button type="button" class="sheet-btn sheet-btn-sm" @click="openEdit(ct)">Edit</button>
          <button v-if="ct.status === 'scheduled'" type="button" class="sheet-btn sheet-btn-danger sheet-btn-sm" @click="quickCancel(ct)">
            <Ban :size="14" /> Cancel
          </button>
          <button type="button" class="sheet-btn sheet-btn-danger sheet-btn-sm" aria-label="Delete CT" @click="deleteTarget = ct">
            <Trash2 :size="14" />
          </button>
        </div>
      </div>
    </div>

    <!-- Add/Edit CT Modal -->
    <div v-if="modalOpen" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="modalOpen = false">
      <form class="modal-panel" @submit.prevent="saveCt">
        <div class="modal-header">
          <h3>{{ editingId ? 'Edit CT' : 'Add CT' }}</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" @click="modalOpen = false"><X :size="16" /></button>
        </div>
        <div v-if="error" class="banner banner-error">
          <span>{{ error }}</span>
          <button v-if="conflictData" type="button" class="sheet-btn sheet-btn-sm" @click="openEdit(conflictData!)">Load latest</button>
        </div>
        <div class="field-group">
          <label class="field-label">Course</label>
          <select v-model="courseId" class="sheet-select" required>
            <option :value="null" disabled>Select course...</option>
            <option v-for="c in crState.courses" :key="c.id" :value="c.id">{{ c.code }} {{ c.title ? `— ${c.title}` : '' }}</option>
          </select>
        </div>
        <div class="field-group">
          <span class="field-label">Sections</span>
          <div class="row-wrap">
            <button
              v-for="s in (['A', 'B', 'C'] as SectionCode[])"
              :key="s"
              type="button"
              class="sheet-btn sheet-btn-sm"
              :class="{ 'sheet-btn-primary': sections.includes(s) }"
              @click="toggleSec(s)"
            >
              Section {{ s }}
            </button>
          </div>
        </div>
        <div class="row-wrap">
          <div class="field-group" style="flex: 1">
            <label class="field-label">Date</label>
            <input v-model="ctDate" type="date" class="sheet-input" required />
          </div>
          <div class="field-group" style="flex: 1">
            <label class="field-label">Start Time</label>
            <input v-model="ctTime" type="time" class="sheet-input" required />
          </div>
        </div>
        <div class="row-wrap">
          <div class="field-group" style="flex: 1">
            <label class="field-label">Duration min (optional, default 30)</label>
            <input v-model="durationMin" type="number" min="5" max="240" class="sheet-input" placeholder="30" />
          </div>
          <div class="field-group" style="flex: 1">
            <label class="field-label">Room (optional)</label>
            <input v-model="room" class="sheet-input" />
          </div>
        </div>
        <div class="field-group">
          <label class="field-label">Status</label>
          <select v-model="status" class="sheet-select">
            <option value="scheduled">Scheduled</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>
        <div class="field-group">
          <label class="field-label">Syllabus</label>
          <textarea v-model="syllabus" class="sheet-textarea" />
        </div>
        <div class="field-group">
          <label class="field-label">Note (optional)</label>
          <input v-model="note" class="sheet-input" />
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="modalOpen = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-primary" :disabled="saving">{{ saving ? 'Saving...' : 'Save CT' }}</button>
        </div>
      </form>
    </div>

    <ConfirmDialog
      v-if="deleteTarget"
      title="Delete CT?"
      :message="`Delete ${deleteTarget.course_code} CT on ${deleteTarget.date}? It can be restored from Activity Log.`"
      confirm-label="Delete"
      :danger="true"
      @cancel="deleteTarget = null"
      @confirm="confirmDelete"
    />

    <NoticePromptModal
      v-if="noticePrompt"
      :default-title="noticePrompt.title"
      :default-body="noticePrompt.body"
      :default-sections="noticePrompt.sections"
      @close="noticePrompt = null"
    />
  </div>
</template>

<style scoped>
.ct-admin-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
</style>
