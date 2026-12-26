<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Undo2, RefreshCw } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { ActivityLogRecord, PaginatedResponse } from '@/types'
import { showToast, syncAllForViewingSection } from '@/stores/app'
import { loadCrData } from '@/stores/cr'
import { formatDhakaDateTime } from '@/utils/time'

const logs = ref<ActivityLogRecord[]>([])
const error = ref('')
const loading = ref(false)

async function loadLogs() {
  loading.value = true
  error.value = ''
  try {
    const res = await apiFetch<PaginatedResponse<ActivityLogRecord>>('/activity-log/?page_size=50')
    logs.value = res.data?.results || []
  } catch (err: any) {
    error.value = err?.message || 'Could not load activity log.'
  } finally {
    loading.value = false
  }
}

async function undoEntry(entry: ActivityLogRecord) {
  error.value = ''
  try {
    const res = await apiFetch<{ detail: string }>(`/activity-log/${entry.id}/undo/`, { method: 'POST' })
    showToast(res.data?.detail || 'Undone.', 'success')
    await Promise.all([loadLogs(), loadCrData()])
    syncAllForViewingSection(false)
  } catch (err: any) {
    error.value = err?.message || 'Could not undo entry.'
  }
}

onMounted(loadLogs)
</script>

<template>
  <div>
    <div class="row-wrap" style="justify-content: space-between; margin-bottom: 10px">
      <p class="muted" style="margin: 0; font-size: 13.5px">Recent edits by all CRs with one-tap undo/restore.</p>
      <button type="button" class="sheet-btn sheet-btn-sm" @click="loadLogs">
        <RefreshCw :size="14" /> Refresh
      </button>
    </div>

    <div v-if="error" class="banner banner-error">{{ error }}</div>
    <div v-if="loading && logs.length === 0" class="empty-state">Loading activity log...</div>
    <div v-else-if="logs.length === 0" class="empty-state">No changes logged yet.</div>

    <div v-else class="log-list">
      <div v-for="item in logs" :key="item.id" class="sheet-card row-wrap" style="justify-content: space-between">
        <div>
          <div class="row-wrap">
            <span class="badge">{{ item.action }}</span>
            <strong>{{ item.summary }}</strong>
          </div>
          <div class="muted" style="font-size: 12.5px; margin-top: 3px">
            {{ item.username || 'system' }} · {{ formatDhakaDateTime(item.created_at) }}
            <span v-if="item.reverted_at"> · Undone by {{ item.reverted_by_username }}</span>
          </div>
        </div>
        <button v-if="item.can_undo" type="button" class="sheet-btn sheet-btn-sm" @click="undoEntry(item)">
          <Undo2 :size="14" /> Undo
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.log-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
</style>
