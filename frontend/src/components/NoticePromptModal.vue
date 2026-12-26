<script setup lang="ts">
import { ref } from 'vue'
import { Bell, CheckCircle, X } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { NoticeRecord, SectionCode } from '@/types'
import { showToast, syncAllForViewingSection } from '@/stores/app'

const props = defineProps<{
  defaultTitle: string
  defaultBody: string
  defaultSections: SectionCode[]
}>()

const emit = defineEmits<{ (e: 'close'): void; (e: 'published', notice: NoticeRecord): void }>()

const step = ref<'ask' | 'compose' | 'notify'>('ask')
const title = ref(props.defaultTitle)
const body = ref(props.defaultBody)
const targetSections = ref<SectionCode[]>([...props.defaultSections])
const pinned = ref(false)
const saving = ref(false)
const error = ref('')
const publishedNotice = ref<NoticeRecord | null>(null)
const notifying = ref(false)

function toggleSection(sec: SectionCode) {
  if (targetSections.value.includes(sec)) {
    targetSections.value = targetSections.value.filter((s) => s !== sec)
  } else {
    targetSections.value = [...targetSections.value, sec]
  }
}

async function publishNotice() {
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
    const res = await apiFetch<NoticeRecord>('/notices/', {
      method: 'POST',
      body: {
        title: title.value.trim(),
        body: body.value.trim(),
        target_sections: targetSections.value,
        pinned: pinned.value,
      },
    })
    publishedNotice.value = res.data as NoticeRecord
    step.value = 'notify'
    showToast('Notice published (push NOT sent yet).', 'success')
    syncAllForViewingSection(true)
    emit('published', res.data as NoticeRecord)
  } catch (err: any) {
    error.value = err?.message || 'Could not publish notice.'
  } finally {
    saving.value = false
  }
}

async function sendPush() {
  if (!publishedNotice.value) return
  notifying.value = true
  error.value = ''
  try {
    await apiFetch(`/notices/${publishedNotice.value.id}/notify/`, { method: 'POST' })
    showToast(`Push notification sent to Section ${targetSections.value.join(', ')}.`, 'success')
    emit('close')
  } catch (err: any) {
    error.value = err?.message || 'Push notification failed. The notice is still safely published.'
  } finally {
    notifying.value = false
  }
}
</script>

<template>
  <div class="modal-backdrop" role="dialog" aria-modal="true" aria-label="Notice board prompt" @click.self="emit('close')">
    <div class="modal-panel">
      <div class="modal-header">
        <h3>
          {{ step === 'ask' ? 'Post this to the notice board?' : step === 'compose' ? 'Draft Notice' : 'Send Notification?' }}
        </h3>
        <button type="button" class="sheet-btn sheet-btn-sm" aria-label="Close" @click="emit('close')">
          <X :size="16" />
        </button>
      </div>

      <div v-if="error" class="banner banner-error">{{ error }}</div>

      <template v-if="step === 'ask'">
        <p style="margin-top: 0">Would you like to post a pre-filled notice about this change to the notice board?</p>
        <div class="sheet-card" style="background: var(--surface-subtle); margin-bottom: 14px">
          <strong>{{ defaultTitle }}</strong>
          <p class="muted" style="margin: 4px 0 0; white-space: pre-wrap; font-size: 13px">{{ defaultBody }}</p>
        </div>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="emit('close')">No</button>
          <button type="button" class="sheet-btn sheet-btn-primary" @click="step = 'compose'">Yes, draft notice</button>
        </div>
      </template>

      <template v-else-if="step === 'compose'">
        <div class="field-group">
          <label class="field-label" for="np-title">Title</label>
          <input id="np-title" v-model="title" class="sheet-input" maxlength="200" />
        </div>
        <div class="field-group">
          <span class="field-label">Target Sections</span>
          <div class="row-wrap">
            <button
              v-for="sec in (['A', 'B', 'C'] as SectionCode[])"
              :key="sec"
              type="button"
              class="sheet-btn sheet-btn-sm"
              :class="{ 'sheet-btn-primary': targetSections.includes(sec) }"
              @click="toggleSection(sec)"
            >
              Section {{ sec }}
            </button>
          </div>
        </div>
        <div class="field-group">
          <label class="field-label" for="np-body">Details</label>
          <textarea id="np-body" v-model="body" class="sheet-textarea" />
        </div>
        <label class="row-wrap" style="margin-bottom: 14px; cursor: pointer">
          <input v-model="pinned" type="checkbox" /> Pin this notice
        </label>
        <p class="muted" style="font-size: 12.5px; margin: 0 0 12px">
          Publishing will <strong>not</strong> send a push notification automatically. You will be offered a Notify button next.
        </p>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="emit('close')">Cancel</button>
          <button type="button" class="sheet-btn sheet-btn-primary" :disabled="saving" @click="publishNotice">
            {{ saving ? 'Publishing...' : 'Publish Notice' }}
          </button>
        </div>
      </template>

      <template v-else>
        <div class="banner banner-success">
          <span class="row-wrap"><CheckCircle :size="16" /> Notice published!</span>
        </div>
        <p>Send a push notification now to <strong>Section {{ targetSections.join(', ') }}</strong>?</p>
        <div class="row-wrap" style="justify-content: flex-end">
          <button type="button" class="sheet-btn" @click="emit('close')">Not now</button>
          <button type="button" class="sheet-btn sheet-btn-primary" :disabled="notifying" @click="sendPush">
            <Bell :size="15" /> {{ notifying ? 'Sending...' : 'Notify' }}
          </button>
        </div>
      </template>
    </div>
  </div>
</template>
