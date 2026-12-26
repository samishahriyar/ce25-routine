<script setup lang="ts">
import { computed, ref } from 'vue'
import { Copy, Trash2, Plus, X } from 'lucide-vue-next'
import { apiFetch, ApiError } from '@/api/client'
import type { BlockAudience, CourseRecord, RoutineBlock, SectionCode, WeekDayPayload } from '@/types'
import { showToast, syncAllForViewingSection } from '@/stores/app'
import { crState, loadCrData } from '@/stores/cr'
import { DAY_NAMES, PERIOD_DEFAULTS, timesForPeriodSpan } from '@/utils/time'
import RoutineGrid from '@/components/RoutineGrid.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'

const gridDays = computed<WeekDayPayload[]>(() => {
  const reg = crState.regularRoutine
  if (!reg) return []
  return reg.days.map((d) => ({
    weekday: d.index,
    name: d.name,
    short: d.short,
    date: '',
    is_holiday: false,
    holiday_note: '',
    holiday_change_id: null,
    blocks: reg.blocks.filter((b) => b.weekday === d.index),
    cts: [],
  }))
})

// Block Editor state
const editorOpen = ref(false)
const editingId = ref<number | null>(null)
const editingVersion = ref<number>(1)
const formMode = ref<'course' | 'reserved'>('course')
const weekday = ref(0)
const startPeriod = ref(1)
const span = ref(1)
const courseId = ref<number | null>(null)
const label = ref('')
const audience = ref<BlockAudience>('all')
const room = ref('')
const startTime = ref('08:00')
const endTime = ref('08:50')
const formError = ref('')
const formWarnings = ref<string[]>([])
const conflictData = ref<any>(null)
const saving = ref(false)

// Inline add course inside editor
const showQuickCourse = ref(false)
const qcCode = ref('')
const qcTitle = ref('')
const qcType = ref<'theory' | 'sessional'>('theory')

// Copy block modal
const copyOpen = ref(false)
const copySection = ref<SectionCode>('A')
const copyWeekday = ref(0)
const copyPeriod = ref(1)
const copySpan = ref(1)
const copyAudience = ref<BlockAudience>('all')
const copyRoom = ref('')
const copyError = ref('')

// Delete confirmation
const confirmDelete = ref(false)

function applyAutoTimes(p: number, sp: number) {
  const maxSpan = 10 - p
  const safeSpan = Math.max(1, Math.min(maxSpan, sp))
  span.value = safeSpan
  const t = timesForPeriodSpan(p, safeSpan)
  startTime.value = t.start
  endTime.value = t.end
}

function onCourseChange() {
  const found = crState.courses.find((c) => c.id === courseId.value)
  if (found && !editingId.value) {
    applyAutoTimes(startPeriod.value, found.course_type === 'sessional' ? 3 : 1)
  }
}

function openAddCell(wd: number, p: number) {
  editingId.value = null
  editingVersion.value = 1
  formMode.value = 'course'
  weekday.value = wd
  startPeriod.value = p
  courseId.value = crState.courses[0]?.id ?? null
  const defaultSpan = crState.courses[0]?.course_type === 'sessional' ? 3 : 1
  label.value = ''
  audience.value = 'all'
  room.value = ''
  applyAutoTimes(p, defaultSpan)
  formError.value = ''
  formWarnings.value = []
  conflictData.value = null
  showQuickCourse.value = false
  editorOpen.value = true
}

function openEditBlock(block: RoutineBlock) {
  editingId.value = block.source_id
  editingVersion.value = block.version
  formMode.value = block.course_id ? 'course' : 'reserved'
  weekday.value = block.weekday
  startPeriod.value = block.start_period
  span.value = block.span
  courseId.value = block.course_id
  label.value = block.label
  audience.value = block.audience
  room.value = block.room
  startTime.value = block.start_time
  endTime.value = block.end_time
  formError.value = ''
  formWarnings.value = []
  conflictData.value = null
  showQuickCourse.value = false
  editorOpen.value = true
}

async function saveBlock() {
  formError.value = ''
  formWarnings.value = []
  conflictData.value = null
  saving.value = true
  const payload = {
    section: crState.editingSection,
    weekday: weekday.value,
    start_period: startPeriod.value,
    span: span.value,
    course: formMode.value === 'course' ? courseId.value : null,
    label: formMode.value === 'reserved' ? label.value.trim() : '',
    audience: audience.value,
    room: room.value.trim(),
    start_time: startTime.value,
    end_time: endTime.value,
    version: editingVersion.value,
  }
  try {
    const res = editingId.value
      ? await apiFetch<any>(`/routine/slots/${editingId.value}/`, { method: 'PATCH', body: payload })
      : await apiFetch<any>('/routine/slots/', { method: 'POST', body: payload })
    const warnings: string[] = res.data?.warnings || []
    if (warnings.length) {
      showToast(`Saved with warning: ${warnings.join(' ')}`, 'warning', 7000)
    } else {
      showToast(editingId.value ? 'Block updated.' : 'Block added.', 'success')
    }
    editorOpen.value = false
    await loadCrData()
    syncAllForViewingSection(false)
  } catch (err: any) {
    if (err instanceof ApiError && err.status === 409) {
      conflictData.value = err.data?.current || null
    }
    formError.value = err?.message || 'Could not save block.'
  } finally {
    saving.value = false
  }
}

function reloadConflictLatest() {
  if (!conflictData.value) return
  const c = conflictData.value
  editingVersion.value = c.version
  weekday.value = c.weekday
  startPeriod.value = c.start_period
  span.value = c.span
  courseId.value = c.course
  formMode.value = c.course ? 'course' : 'reserved'
  label.value = c.label || ''
  audience.value = c.audience
  room.value = c.room || ''
  startTime.value = c.start_time
  endTime.value = c.end_time
  conflictData.value = null
  formError.value = 'Loaded latest values. Review and save again.'
}

async function deleteBlock() {
  if (!editingId.value) return
  try {
    await apiFetch(`/routine/slots/${editingId.value}/`, {
      method: 'DELETE',
      body: { version: editingVersion.value },
    })
    showToast('Block deleted.', 'info')
    confirmDelete.value = false
    editorOpen.value = false
    await loadCrData()
    syncAllForViewingSection(false)
  } catch (err: any) {
    confirmDelete.value = false
    formError.value = err?.message || 'Could not delete block.'
  }
}

function openCopyModal() {
  copySection.value = crState.editingSection
  copyWeekday.value = weekday.value
  copyPeriod.value = startPeriod.value
  copySpan.value = span.value
  copyAudience.value = audience.value
  copyRoom.value = room.value
  copyError.value = ''
  copyOpen.value = true
}

async function submitCopy() {
  if (!editingId.value) return
  copyError.value = ''
  try {
    const res = await apiFetch<any>(`/routine/slots/${editingId.value}/copy/`, {
      method: 'POST',
      body: {
        section: copySection.value,
        weekday: copyWeekday.value,
        start_period: copyPeriod.value,
        span: copySpan.value,
        audience: copyAudience.value,
        room: copyRoom.value.trim(),
      },
    })
    const warnings: string[] = res.data?.warnings || []
    showToast(
      warnings.length ? `Copied with warning: ${warnings.join(' ')}` : `Copied to Section ${copySection.value}.`,
      warnings.length ? 'warning' : 'success'
    )
    copyOpen.value = false
    editorOpen.value = false
    await loadCrData()
    syncAllForViewingSection(false)
  } catch (err: any) {
    copyError.value = err?.message || 'Could not copy block.'
  }
}

async function quickAddCourse() {
  if (!qcCode.value.trim()) return
  try {
    const res = await apiFetch<CourseRecord>('/courses/', {
      method: 'POST',
      body: { code: qcCode.value.trim(), title: qcTitle.value.trim(), course_type: qcType.value },
    })
    const created = res.data as CourseRecord
    crState.courses.push(created)
    courseId.value = created.id
    qcCode.value = ''
    qcTitle.value = ''
    showQuickCourse.value = false
    onCourseChange()
    showToast(`Added course ${created.code}.`, 'success')
  } catch (err: any) {
    formError.value = err?.message || 'Could not add course.'
  }
}
</script>

<template>
  <div>
    <div class="row-wrap" style="justify-content: space-between; margin-bottom: 10px">
      <p class="muted" style="margin: 0; font-size: 13.5px">
        Tap an empty cell to add a class, or tap an existing block to edit, copy, or delete.
      </p>
      <button type="button" class="sheet-btn sheet-btn-primary sheet-btn-sm" @click="openAddCell(0, 1)">
        <Plus :size="15" /> Add Block
      </button>
    </div>

    <div v-if="crState.loading && !crState.regularRoutine" class="empty-state">Loading routine grid...</div>

    <RoutineGrid
      v-else-if="crState.regularRoutine"
      :days="gridDays"
      :periods="crState.regularRoutine.periods"
      :editable="true"
      @add-cell="openAddCell"
      @edit-block="openEditBlock"
    />

    <!-- Block Editor Modal -->
    <div v-if="editorOpen" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="editorOpen = false">
      <form class="modal-panel" @submit.prevent="saveBlock">
        <div class="modal-header">
          <h3>{{ editingId ? 'Edit Routine Block' : 'Add Routine Block' }} (Sec {{ crState.editingSection }})</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" aria-label="Close" @click="editorOpen = false">
            <X :size="16" />
          </button>
        </div>

        <div v-if="formError" class="banner banner-error">
          <span>{{ formError }}</span>
          <button v-if="conflictData" type="button" class="sheet-btn sheet-btn-sm" @click="reloadConflictLatest">
            Load latest
          </button>
        </div>
        <div v-for="(w, i) in formWarnings" :key="i" class="banner banner-warning">{{ w }}</div>

        <div class="row-wrap" style="margin-bottom: 12px">
          <button type="button" class="sheet-btn sheet-btn-sm" :class="{ 'sheet-btn-primary': formMode === 'course' }" @click="formMode = 'course'">
            Course Class
          </button>
          <button type="button" class="sheet-btn sheet-btn-sm" :class="{ 'sheet-btn-primary': formMode === 'reserved' }" @click="formMode = 'reserved'">
            Ordinary Label (not a class)
          </button>
        </div>

        <template v-if="formMode === 'course'">
          <div class="field-group">
            <label class="field-label" for="be-course">Course</label>
            <div class="row-wrap" style="flex-wrap: nowrap">
              <select id="be-course" v-model="courseId" class="sheet-select" required @change="onCourseChange">
                <option :value="null" disabled>Select a course...</option>
                <option v-for="c in crState.courses" :key="c.id" :value="c.id">
                  {{ c.code }} ({{ c.course_type }}) {{ c.title ? `— ${c.title}` : '' }}
                </option>
              </select>
              <button type="button" class="sheet-btn sheet-btn-sm" title="Quick add course" @click="showQuickCourse = !showQuickCourse">
                + Course
              </button>
            </div>
          </div>

          <!-- Inline add course without leaving grid -->
          <div v-if="showQuickCourse" class="sheet-card" style="background: var(--surface-subtle); margin-bottom: 12px">
            <div class="field-label" style="margin-bottom: 6px">New Course</div>
            <div class="row-wrap">
              <input v-model="qcCode" class="sheet-input" placeholder="Code (e.g. CE 101)" style="flex: 1" />
              <select v-model="qcType" class="sheet-select" style="width: 125px">
                <option value="theory">Theory</option>
                <option value="sessional">Sessional</option>
              </select>
            </div>
            <div class="row-wrap" style="margin-top: 8px">
              <input v-model="qcTitle" class="sheet-input" placeholder="Title (optional)" style="flex: 1" />
              <button type="button" class="sheet-btn sheet-btn-primary sheet-btn-sm" @click="quickAddCourse">Add</button>
            </div>
          </div>
        </template>

        <div v-else class="field-group">
          <label class="field-label" for="be-label">Label Text</label>
          <input id="be-label" v-model="label" class="sheet-input" placeholder="e.g. Reserved for CT / Break" required />
          <span class="muted" style="font-size: 12px">Ordinary label only — does not block classes, CTs, or Free Slot Finder.</span>
        </div>

        <div class="form-grid-2">
          <div class="field-group">
            <label class="field-label" for="be-day">Day</label>
            <select id="be-day" v-model.number="weekday" class="sheet-select">
              <option v-for="(name, idx) in DAY_NAMES" :key="idx" :value="idx">{{ name }}</option>
            </select>
          </div>
          <div class="field-group">
            <label class="field-label" for="be-aud">Audience</label>
            <select id="be-aud" v-model="audience" class="sheet-select">
              <option value="all">Whole Section ({{ crState.editingSection }})</option>
              <option value="sub1">Subsection 1 ({{ crState.editingSection }}1)</option>
              <option value="sub2">Subsection 2 ({{ crState.editingSection }}2)</option>
            </select>
          </div>
        </div>

        <div class="form-grid-2">
          <div class="field-group">
            <label class="field-label" for="be-period">Start Period</label>
            <select id="be-period" v-model.number="startPeriod" class="sheet-select" @change="applyAutoTimes(startPeriod, span)">
              <option v-for="p in PERIOD_DEFAULTS" :key="p.number" :value="p.number">
                P{{ p.number }} ({{ p.label }})
              </option>
            </select>
          </div>
          <div class="field-group">
            <label class="field-label" for="be-span">Span (columns)</label>
            <select id="be-span" v-model.number="span" class="sheet-select" @change="applyAutoTimes(startPeriod, span)">
              <option v-for="n in (10 - startPeriod)" :key="n" :value="n">{{ n }} {{ n === 1 ? 'period' : 'periods' }}</option>
            </select>
          </div>
        </div>

        <div class="form-grid-2">
          <div class="field-group">
            <label class="field-label" for="be-st">Start Time (editable)</label>
            <input id="be-st" v-model="startTime" type="time" class="sheet-input" required />
          </div>
          <div class="field-group">
            <label class="field-label" for="be-et">End Time (editable)</label>
            <input id="be-et" v-model="endTime" type="time" class="sheet-input" required />
          </div>
        </div>

        <div class="field-group">
          <label class="field-label" for="be-room">Room (optional)</label>
          <input id="be-room" v-model="room" class="sheet-input" placeholder="Leave blank if TBA" />
        </div>

        <div class="row-wrap" style="justify-content: space-between; margin-top: 10px">
          <div class="row-wrap">
            <button v-if="editingId" type="button" class="sheet-btn sheet-btn-danger sheet-btn-sm" @click="confirmDelete = true">
              <Trash2 :size="14" /> Delete
            </button>
            <button v-if="editingId" type="button" class="sheet-btn sheet-btn-sm" @click="openCopyModal">
              <Copy :size="14" /> Copy
            </button>
          </div>
          <div class="row-wrap">
            <button type="button" class="sheet-btn" @click="editorOpen = false">Cancel</button>
            <button type="submit" class="sheet-btn sheet-btn-primary" :disabled="saving">
              {{ saving ? 'Saving...' : 'Save Block' }}
            </button>
          </div>
        </div>
      </form>
    </div>

    <!-- Copy Block Modal -->
    <div v-if="copyOpen" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="copyOpen = false">
      <form class="modal-panel" style="max-width: 440px" @submit.prevent="submitCopy">
        <div class="modal-header">
          <h3>Copy Block</h3>
        </div>
        <div v-if="copyError" class="banner banner-error">{{ copyError }}</div>
        <div class="form-grid-2">
          <div class="field-group">
            <label class="field-label">Target Section</label>
            <select v-model="copySection" class="sheet-select">
              <option value="A">Section A</option>
              <option value="B">Section B</option>
              <option value="C">Section C</option>
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Target Day</label>
            <select v-model.number="copyWeekday" class="sheet-select">
              <option v-for="(name, idx) in DAY_NAMES" :key="idx" :value="idx">{{ name }}</option>
            </select>
          </div>
        </div>
        <div class="form-grid-2">
          <div class="field-group">
            <label class="field-label">Start Period</label>
            <select v-model.number="copyPeriod" class="sheet-select">
              <option v-for="p in PERIOD_DEFAULTS" :key="p.number" :value="p.number">P{{ p.number }} ({{ p.label }})</option>
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Span</label>
            <input v-model.number="copySpan" type="number" min="1" :max="10 - copyPeriod" class="sheet-input" />
          </div>
        </div>
        <div class="form-grid-2">
          <div class="field-group">
            <label class="field-label">Audience</label>
            <select v-model="copyAudience" class="sheet-select">
              <option value="all">Whole Section</option>
              <option value="sub1">Subsection 1</option>
              <option value="sub2">Subsection 2</option>
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Room</label>
            <input v-model="copyRoom" class="sheet-input" />
          </div>
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="copyOpen = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-primary">Copy Here</button>
        </div>
      </form>
    </div>

    <ConfirmDialog
      v-if="confirmDelete"
      title="Delete routine block?"
      message="This removes the block from the regular routine (it can be restored later from Activity Log)."
      confirm-label="Delete"
      :danger="true"
      @cancel="confirmDelete = false"
      @confirm="deleteBlock"
    />
  </div>
</template>

<style scoped>
.form-grid-2 {
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}

@media (min-width: 520px) {
  .form-grid-2 {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
