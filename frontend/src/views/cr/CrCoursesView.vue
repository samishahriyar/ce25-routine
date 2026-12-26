<script setup lang="ts">
import { ref } from 'vue'
import { Plus, Trash2 } from 'lucide-vue-next'
import { apiFetch, ApiError } from '@/api/client'
import type { CourseRecord } from '@/types'
import { showToast, syncAllForViewingSection } from '@/stores/app'
import { crState, loadCrData } from '@/stores/cr'
import ConfirmDialog from '@/components/ConfirmDialog.vue'

const error = ref('')

// Course form
const cEditId = ref<number | null>(null)
const cVersion = ref(1)
const cCode = ref('')
const cTitle = ref('')
const cType = ref<'theory' | 'sessional'>('theory')

const deleteTarget = ref<{ id: number; version: number; label: string } | null>(null)

function resetCourse() {
  cEditId.value = null
  cVersion.value = 1
  cCode.value = ''
  cTitle.value = ''
  cType.value = 'theory'
}

function editCourse(c: CourseRecord) {
  cEditId.value = c.id
  cVersion.value = c.version
  cCode.value = c.code
  cTitle.value = c.title
  cType.value = c.course_type
}

async function saveCourse() {
  error.value = ''
  try {
    if (cEditId.value) {
      await apiFetch(`/courses/${cEditId.value}/`, {
        method: 'PATCH',
        body: { code: cCode.value.trim(), title: cTitle.value.trim(), course_type: cType.value, version: cVersion.value },
      })
      showToast('Course updated across the whole site.', 'success')
    } else {
      await apiFetch('/courses/', {
        method: 'POST',
        body: { code: cCode.value.trim(), title: cTitle.value.trim(), course_type: cType.value },
      })
      showToast('Course added.', 'success')
    }
    resetCourse()
    await loadCrData()
    syncAllForViewingSection(false)
  } catch (err: any) {
    if (err instanceof ApiError && err.status === 409 && err.data?.current) {
      editCourse(err.data.current)
    }
    error.value = err?.message || 'Could not save course.'
  }
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  const t = deleteTarget.value
  try {
    await apiFetch(`/courses/${t.id}/`, { method: 'DELETE', body: { version: t.version } })
    showToast(`Deleted ${t.label}.`, 'info')
    deleteTarget.value = null
    await loadCrData()
    syncAllForViewingSection(false)
  } catch (err: any) {
    deleteTarget.value = null
    error.value = err?.message || 'Could not delete course.'
  }
}
</script>

<template>
  <div>
    <p class="muted" style="margin: 0 0 10px; font-size: 13.5px">
      Editing a course code or title once updates every routine slot, change, and CT that uses it.
    </p>

    <div v-if="error" class="banner banner-error">{{ error }}</div>

    <form class="sheet-card" style="margin-bottom: 12px" @submit.prevent="saveCourse">
      <div class="row-wrap">
        <input v-model="cCode" class="sheet-input" placeholder="Course code (e.g. CE 101)" style="flex: 1; min-width: 140px" required />
        <input v-model="cTitle" class="sheet-input" placeholder="Title (optional)" style="flex: 2; min-width: 180px" />
        <select v-model="cType" class="sheet-select" style="width: 130px">
          <option value="theory">Theory</option>
          <option value="sessional">Sessional</option>
        </select>
        <button type="submit" class="sheet-btn sheet-btn-primary">
          <Plus :size="15" /> {{ cEditId ? 'Update' : 'Add' }}
        </button>
        <button v-if="cEditId" type="button" class="sheet-btn" @click="resetCourse">Cancel</button>
      </div>
    </form>

    <div v-if="crState.courses.length === 0" class="empty-state">No courses added yet.</div>
    <div v-else class="item-list">
      <div v-for="c in crState.courses" :key="c.id" class="sheet-card row-wrap" style="justify-content: space-between">
        <div>
          <strong>{{ c.code }}</strong>
          <span class="badge" style="margin-left: 6px; text-transform: capitalize">{{ c.course_type }}</span>
          <div class="muted" style="font-size: 13px">{{ c.title || 'Not added yet' }}</div>
        </div>
        <div class="row-wrap">
          <button type="button" class="sheet-btn sheet-btn-sm" @click="editCourse(c)">Edit</button>
          <button type="button" class="sheet-btn sheet-btn-danger sheet-btn-sm" aria-label="Delete course" @click="deleteTarget = { id: c.id, version: c.version, label: c.code }">
            <Trash2 :size="14" />
          </button>
        </div>
      </div>
    </div>

    <ConfirmDialog
      v-if="deleteTarget"
      :title="`Delete ${deleteTarget.label}?`"
      message="Soft-delete this course? It can be restored from Activity Log."
      confirm-label="Delete"
      :danger="true"
      @cancel="deleteTarget = null"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.item-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
</style>
