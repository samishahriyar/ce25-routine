<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { CalendarOff, Plus, Repeat, Undo2, X } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { BlockAudience, RoutineBlock, WeekRoutineResponse } from '@/types'
import { showToast, syncAllForViewingSection } from '@/stores/app'
import { crState } from '@/stores/cr'
import { formatShortDate, formatTime12h, getDhakaClock, PERIOD_DEFAULTS, timesForPeriodSpan } from '@/utils/time'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import NoticePromptModal from '@/components/NoticePromptModal.vue'

const selectedDate = ref(getDhakaClock().dateStr)
const weekData = ref<WeekRoutineResponse | null>(null)
const error = ref('')
const modalError = ref('')

const dayPayload = computed(() =>
  weekData.value?.days.find((d) => d.date === selectedDate.value) || null
)

const isOffDay = computed(() => {
  const dt = new Date(`${selectedDate.value}T00:00:00Z`)
  return dt.getUTCDay() === 4 || dt.getUTCDay() === 5
})

async function loadWeek() {
  error.value = ''
  try {
    const res = await apiFetch<WeekRoutineResponse>(
      `/routine/week/?section=${crState.editingSection}&start=${selectedDate.value}`
    )
    weekData.value = res.data
  } catch (err: any) {
    error.value = err?.message || 'Could not load week.'
  }
}

watch([selectedDate, () => crState.editingSection], loadWeek)
onMounted(loadWeek)

// Modals
const showAddModal = ref(false)
const addCourseId = ref<number | null>(null)
const addLabel = ref('')
const addPeriod = ref(1)
const addSpan = ref(1)
const addAudience = ref<BlockAudience>('all')
const addRoom = ref('')
const addNote = ref('')
const addStart = ref('08:00')
const addEnd = ref('08:50')

const showRescheduleModal = ref(false)
const resBlock = ref<RoutineBlock | null>(null)
const resNewDate = ref('')
const resNewPeriod = ref(1)
const resNewSpan = ref(1)
const resNewRoom = ref('')
const resNote = ref('')

const showHolidayModal = ref(false)
const holidayNote = ref('')

const undoTarget = ref<{ changeId: number; version: number; label: string } | null>(null)

// Post-action notice prompt
const noticePrompt = ref<{ title: string; body: string } | null>(null)

function syncAddTimes() {
  const t = timesForPeriodSpan(addPeriod.value, addSpan.value)
  addStart.value = t.start
  addEnd.value = t.end
}

function openAdd() {
  modalError.value = ''
  addCourseId.value = crState.courses[0]?.id ?? null
  addLabel.value = ''
  addPeriod.value = 1
  addSpan.value = crState.courses[0]?.course_type === 'sessional' ? 3 : 1
  addAudience.value = 'all'
  addRoom.value = ''
  addNote.value = ''
  syncAddTimes()
  showAddModal.value = true
}

function openReschedule(b: RoutineBlock) {
  modalError.value = ''
  resBlock.value = b
  resNewDate.value = selectedDate.value
  resNewPeriod.value = b.start_period
  resNewSpan.value = b.span
  resNewRoom.value = b.room
  resNote.value = ''
  showRescheduleModal.value = true
}

function openHoliday() {
  modalError.value = ''
  showHolidayModal.value = true
}

async function cancelClass(b: RoutineBlock) {
  error.value = ''
  try {
    await apiFetch('/routine/changes/', {
      method: 'POST',
      body: {
        section: crState.editingSection,
        date: selectedDate.value,
        kind: 'cancel',
        cancelled_slot: b.source_id,
        note: 'Cancelled by CR',
      },
    })
    showToast(`Cancelled ${b.display_code} on ${selectedDate.value}.`, 'success')
    await loadWeek()
    syncAllForViewingSection(false)
    noticePrompt.value = {
      title: `Class Cancelled: ${b.display_code} (${crState.editingSection})`,
      body: `${b.display_code} (${b.audience_label}) scheduled on ${formatShortDate(selectedDate.value)} at ${formatTime12h(b.start_time, true)}–${formatTime12h(b.end_time, true)} has been cancelled.`,
    }
  } catch (err: any) {
    error.value = err?.message || 'Could not cancel class.'
  }
}

async function submitAdd() {
  modalError.value = ''
  try {
    const res = await apiFetch<any>('/routine/changes/', {
      method: 'POST',
      body: {
        section: crState.editingSection,
        date: selectedDate.value,
        kind: 'add',
        course: addCourseId.value,
        label: addCourseId.value ? '' : addLabel.value.trim(),
        start_period: addPeriod.value,
        span: addSpan.value,
        audience: addAudience.value,
        room: addRoom.value.trim(),
        start_time: addStart.value,
        end_time: addEnd.value,
        note: addNote.value.trim(),
      },
    })
    const name = crState.courses.find((c) => c.id === addCourseId.value)?.code || addLabel.value || 'Class'
    showAddModal.value = false
    showToast(
      res.data?.warnings?.length ? `Added with warning: ${res.data.warnings.join(' ')}` : `Added ${name}.`,
      res.data?.warnings?.length ? 'warning' : 'success'
    )
    await loadWeek()
    syncAllForViewingSection(false)
    noticePrompt.value = {
      title: `Extra Class: ${name} (${crState.editingSection})`,
      body: `${name} added on ${formatShortDate(selectedDate.value)} at ${formatTime12h(addStart.value, true)}–${formatTime12h(addEnd.value, true)}${addRoom.value ? ` in Room ${addRoom.value}` : ''}.${addNote.value ? `\nNote: ${addNote.value}` : ''}`,
    }
  } catch (err: any) {
    modalError.value = err?.message || 'Could not add class.'
  }
}

async function submitReschedule() {
  if (!resBlock.value) return
  modalError.value = ''
  try {
    const b = resBlock.value
    const res = await apiFetch<any>('/routine/changes/reschedule/', {
      method: 'POST',
      body: {
        cancelled_slot: b.source_id,
        old_date: selectedDate.value,
        new_date: resNewDate.value,
        new_start_period: resNewPeriod.value,
        new_span: resNewSpan.value,
        new_room: resNewRoom.value.trim(),
        note: resNote.value.trim(),
      },
    })
    const nt = timesForPeriodSpan(resNewPeriod.value, resNewSpan.value)
    showRescheduleModal.value = false
    showToast(
      res.data?.warnings?.length ? `Rescheduled with warning: ${res.data.warnings.join(' ')}` : 'Class rescheduled.',
      res.data?.warnings?.length ? 'warning' : 'success'
    )
    await loadWeek()
    syncAllForViewingSection(false)
    noticePrompt.value = {
      title: `Rescheduled: ${b.display_code} (${crState.editingSection})`,
      body: `${b.display_code} moved from ${formatShortDate(selectedDate.value)} ${formatTime12h(b.start_time, true)} to ${formatShortDate(resNewDate.value)} ${formatTime12h(nt.start, true)}–${formatTime12h(nt.end, true)}${resNewRoom.value ? ` (Room ${resNewRoom.value})` : ''}.${resNote.value ? `\nNote: ${resNote.value}` : ''}`,
    }
  } catch (err: any) {
    modalError.value = err?.message || 'Could not reschedule class.'
  }
}

async function submitHoliday() {
  modalError.value = ''
  try {
    await apiFetch('/routine/changes/cancel-day/', {
      method: 'POST',
      body: { section: crState.editingSection, date: selectedDate.value, note: holidayNote.value.trim() },
    })
    showHolidayModal.value = false
    showToast(`Cancelled whole day on ${selectedDate.value}.`, 'success')
    await loadWeek()
    syncAllForViewingSection(false)
    noticePrompt.value = {
      title: `Classes Cancelled: ${formatShortDate(selectedDate.value)} (Sec ${crState.editingSection})`,
      body: `All classes for Section ${crState.editingSection} on ${formatShortDate(selectedDate.value)} are cancelled.${holidayNote.value ? ` Reason: ${holidayNote.value}` : ''}`,
    }
    holidayNote.value = ''
  } catch (err: any) {
    modalError.value = err?.message || 'Could not cancel whole day.'
  }
}

async function confirmUndoChange() {
  if (!undoTarget.value) return
  try {
    await apiFetch(`/routine/changes/${undoTarget.value.changeId}/`, {
      method: 'DELETE',
      body: { version: undoTarget.value.version },
    })
    showToast('Change removed.', 'info')
    undoTarget.value = null
    await loadWeek()
    syncAllForViewingSection(false)
  } catch (err: any) {
    undoTarget.value = null
    error.value = err?.message || 'Could not undo change.'
  }
}
</script>

<template>
  <div>
    <div class="sheet-card" style="margin-bottom: 12px">
      <div class="row-wrap" style="justify-content: space-between">
        <div class="row-wrap">
          <label class="field-label" for="chg-date" style="margin: 0">Date</label>
          <input id="chg-date" v-model="selectedDate" type="date" class="sheet-input" style="width: auto" />
        </div>
        <div class="row-wrap">
          <button type="button" class="sheet-btn sheet-btn-primary sheet-btn-sm" :disabled="isOffDay" @click="openAdd">
            <Plus :size="15" /> Add Class
          </button>
          <button type="button" class="sheet-btn sheet-btn-danger sheet-btn-sm" :disabled="isOffDay" @click="openHoliday">
            <CalendarOff :size="15" /> Cancel Whole Day
          </button>
        </div>
      </div>
      <div v-if="weekData" class="suggested-days" role="group" aria-labelledby="suggested-days-label">
        <span id="suggested-days-label" class="suggested-days-label">Suggested days (Sat–Wed of selected week)</span>
        <div class="row-wrap">
          <button
            v-for="d in weekData.days"
            :key="d.date"
            type="button"
            class="sheet-btn sheet-btn-sm"
            :class="{ 'sheet-btn-primary': d.date === selectedDate }"
            @click="selectedDate = d.date"
          >
            {{ d.short }} {{ formatShortDate(d.date) }}
          </button>
        </div>
      </div>
    </div>

    <div v-if="error" class="banner banner-error">{{ error }}</div>

    <div v-if="isOffDay" class="empty-state">
      <h3>Thursday / Friday (Off day)</h3>
      <p style="margin: 0">Pick a Saturday–Wednesday date to make changes.</p>
    </div>

    <div v-else-if="dayPayload" class="change-list">
      <div v-if="dayPayload.is_holiday" class="banner banner-error">
        <span>Whole day cancelled: {{ dayPayload.holiday_note || 'Holiday' }}</span>
        <button
          v-if="dayPayload.holiday_change_id"
          type="button"
          class="sheet-btn sheet-btn-sm"
          @click="undoTarget = { changeId: dayPayload.holiday_change_id, version: 1, label: 'whole-day cancellation' }"
        >
          <Undo2 :size="14" /> Undo
        </button>
      </div>

      <div v-if="dayPayload.blocks.length === 0" class="empty-state">
        <p style="margin: 0">No classes on this day.</p>
      </div>

      <div
        v-for="b in dayPayload.blocks"
        :key="b.block_id"
        class="sheet-card row-wrap"
        style="justify-content: space-between"
      >
        <div>
          <div class="row-wrap">
            <strong>{{ b.display_code }}</strong>
            <span class="badge">{{ b.audience_label }}</span>
            <span v-if="b.state === 'added'" class="badge badge-added">Added</span>
            <span v-if="b.state === 'cancelled'" class="badge badge-cancelled">Cancelled</span>
          </div>
          <div class="muted" style="font-size: 13px; margin-top: 3px">
            P{{ b.start_period }}<template v-if="b.span > 1">-P{{ b.start_period + b.span - 1 }}</template>
            · {{ formatTime12h(b.start_time, true) }}–{{ formatTime12h(b.end_time, true) }}
            <span v-if="b.room"> · Room {{ b.room }}</span>
          </div>
          <div v-if="b.note" style="font-size: 12.5px; margin-top: 2px">{{ b.note }}</div>
        </div>

        <div class="row-wrap">
          <template v-if="b.source_type === 'regular' && b.state === 'unchanged'">
            <button type="button" class="sheet-btn sheet-btn-sm" @click="openReschedule(b)">
              <Repeat :size="14" /> Reschedule
            </button>
            <button type="button" class="sheet-btn sheet-btn-danger sheet-btn-sm" @click="cancelClass(b)">
              Cancel
            </button>
          </template>
          <button
            v-else-if="b.change_id && !b.is_holiday_cancel"
            type="button"
            class="sheet-btn sheet-btn-sm"
            @click="undoTarget = { changeId: b.change_id, version: b.version, label: `${b.state} ${b.display_code}` }"
          >
            <Undo2 :size="14" /> Undo
          </button>
        </div>
      </div>
    </div>

    <!-- Add Class Modal -->
    <div v-if="showAddModal" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="showAddModal = false">
      <form class="modal-panel" @submit.prevent="submitAdd">
        <div class="modal-header">
          <h3>Add Class on {{ formatShortDate(selectedDate) }}</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" @click="showAddModal = false"><X :size="16" /></button>
        </div>
        <div v-if="modalError" class="banner banner-error" role="alert">{{ modalError }}</div>
        <div class="field-group">
          <label class="field-label">Course (optional for reserved)</label>
          <select v-model="addCourseId" class="sheet-select">
            <option :value="null">— Custom / Reserved label —</option>
            <option v-for="c in crState.courses" :key="c.id" :value="c.id">{{ c.code }} ({{ c.course_type }})</option>
          </select>
        </div>
        <div v-if="!addCourseId" class="field-group">
          <label class="field-label">Label</label>
          <input v-model="addLabel" class="sheet-input" required />
        </div>
        <div class="row-wrap">
          <div class="field-group" style="flex: 1">
            <label class="field-label">Period</label>
            <select v-model.number="addPeriod" class="sheet-select" @change="syncAddTimes">
              <option v-for="p in PERIOD_DEFAULTS" :key="p.number" :value="p.number">P{{ p.number }} ({{ p.label }})</option>
            </select>
          </div>
          <div class="field-group" style="flex: 1">
            <label class="field-label">Span</label>
            <input v-model.number="addSpan" type="number" min="1" :max="10 - addPeriod" class="sheet-input" @change="syncAddTimes" />
          </div>
        </div>
        <div class="row-wrap">
          <div class="field-group" style="flex: 1">
            <label class="field-label">Start Time</label>
            <input v-model="addStart" type="time" class="sheet-input" required />
          </div>
          <div class="field-group" style="flex: 1">
            <label class="field-label">End Time</label>
            <input v-model="addEnd" type="time" class="sheet-input" required />
          </div>
        </div>
        <div class="row-wrap">
          <div class="field-group" style="flex: 1">
            <label class="field-label">Audience</label>
            <select v-model="addAudience" class="sheet-select">
              <option value="all">Whole Section</option>
              <option value="sub1">Subsection 1</option>
              <option value="sub2">Subsection 2</option>
            </select>
          </div>
          <div class="field-group" style="flex: 1">
            <label class="field-label">Room</label>
            <input v-model="addRoom" class="sheet-input" />
          </div>
        </div>
        <div class="field-group">
          <label class="field-label">Note (optional)</label>
          <input v-model="addNote" class="sheet-input" placeholder="e.g. Extra makeup class" />
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="showAddModal = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-primary">Add Class</button>
        </div>
      </form>
    </div>

    <!-- Reschedule Modal -->
    <div v-if="showRescheduleModal && resBlock" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="showRescheduleModal = false">
      <form class="modal-panel" @submit.prevent="submitReschedule">
        <div class="modal-header">
          <h3>Reschedule {{ resBlock.display_code }}</h3>
          <button type="button" class="sheet-btn sheet-btn-sm" @click="showRescheduleModal = false"><X :size="16" /></button>
        </div>
        <div v-if="modalError" class="banner banner-error" role="alert">{{ modalError }}</div>
        <p class="muted" style="margin-top: 0; font-size: 13px">
          Creates a linked cancellation on {{ formatShortDate(selectedDate) }} and added class on the new date.
        </p>
        <div class="field-group">
          <label class="field-label">New Date</label>
          <input v-model="resNewDate" type="date" class="sheet-input" required />
        </div>
        <div class="row-wrap">
          <div class="field-group" style="flex: 1">
            <label class="field-label">New Period</label>
            <select v-model.number="resNewPeriod" class="sheet-select">
              <option v-for="p in PERIOD_DEFAULTS" :key="p.number" :value="p.number">P{{ p.number }} ({{ p.label }})</option>
            </select>
          </div>
          <div class="field-group" style="flex: 1">
            <label class="field-label">Span</label>
            <input v-model.number="resNewSpan" type="number" min="1" :max="10 - resNewPeriod" class="sheet-input" />
          </div>
        </div>
        <div class="field-group">
          <label class="field-label">Room</label>
          <input v-model="resNewRoom" class="sheet-input" />
        </div>
        <div class="field-group">
          <label class="field-label">Note</label>
          <input v-model="resNote" class="sheet-input" />
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="showRescheduleModal = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-primary">Reschedule</button>
        </div>
      </form>
    </div>

    <!-- Cancel Whole Day Modal -->
    <div v-if="showHolidayModal" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="showHolidayModal = false">
      <form class="modal-panel" style="max-width: 440px" @submit.prevent="submitHoliday">
        <div class="modal-header">
          <h3>Cancel Whole Day ({{ formatShortDate(selectedDate) }})</h3>
        </div>
        <div v-if="modalError" class="banner banner-error" role="alert">{{ modalError }}</div>
        <div class="field-group">
          <label class="field-label">Reason (e.g., Holiday)</label>
          <input v-model="holidayNote" class="sheet-input" required placeholder="Reason for cancelling all classes" />
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="showHolidayModal = false">Cancel</button>
          <button type="submit" class="sheet-btn sheet-btn-danger">Cancel Whole Day</button>
        </div>
      </form>
    </div>

    <ConfirmDialog
      v-if="undoTarget"
      title="Undo change?"
      :message="`Remove this ${undoTarget.label}?`"
      confirm-label="Undo"
      @cancel="undoTarget = null"
      @confirm="confirmUndoChange"
    />

    <NoticePromptModal
      v-if="noticePrompt"
      :default-title="noticePrompt.title"
      :default-body="noticePrompt.body"
      :default-sections="[crState.editingSection]"
      @close="noticePrompt = null"
    />
  </div>
</template>

<style scoped>
.suggested-days {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 10px;
}

.suggested-days-label {
  font-size: 0.72rem;
  font-weight: 500;
  letter-spacing: 0.01em;
  color: var(--text-muted);
}

.change-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
</style>
