<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { Pin, Paperclip, ArrowLeft, ExternalLink } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { NoticeRecord } from '@/types'
import { appState, isNoticeUnread, markNoticeRead } from '@/stores/app'
import { formatDhakaDateTime, linkifyPlainText } from '@/utils/time'

const route = useRoute()
const showAllSections = ref(false)
const deepLinkNotice = ref<NoticeRecord | null>(null)
const deepLinkError = ref('')
const loadingDeep = ref(false)

const detailId = computed(() => {
  const raw = route.params.id
  return raw ? Number(raw) : null
})

const filteredNotices = computed(() => {
  if (showAllSections.value) return appState.notices
  return appState.notices.filter((n) => n.target_sections.includes(appState.savedSection))
})

async function loadDetail(id: number) {
  loadingDeep.value = true
  deepLinkError.value = ''
  const cached = appState.notices.find((n) => n.id === id)
  if (cached) {
    deepLinkNotice.value = cached
    markNoticeRead(id)
  }
  try {
    const res = await apiFetch<NoticeRecord>(`/notices/${id}/`)
    deepLinkNotice.value = res.data as NoticeRecord
    markNoticeRead(id)
  } catch (err: any) {
    if (!cached) deepLinkError.value = err?.message || 'Notice not found.'
  } finally {
    loadingDeep.value = false
  }
}

watch(detailId, (id) => {
  if (id) loadDetail(id)
  else deepLinkNotice.value = null
})

onMounted(() => {
  if (detailId.value) loadDetail(detailId.value)
})

function openNotice(n: NoticeRecord) {
  markNoticeRead(n.id)
}

function isImage(mime: string) {
  return mime.startsWith('image/')
}
</script>

<template>
  <section>
    <!-- Deep-linked notice detail view (/notices/:id) -->
    <template v-if="detailId">
      <RouterLink to="/notices" class="sheet-btn sheet-btn-sm" style="margin-bottom: 12px">
        <ArrowLeft :size="15" /> All Notices
      </RouterLink>
      <div v-if="loadingDeep && !deepLinkNotice" class="empty-state">Loading notice...</div>
      <div v-else-if="deepLinkError" class="banner banner-error">{{ deepLinkError }}</div>
      <article v-else-if="deepLinkNotice" class="sheet-card notice-detail">
        <div class="row-wrap" style="justify-content: space-between; margin-bottom: 6px">
          <div class="row-wrap">
            <span v-if="deepLinkNotice.pinned" class="badge badge-accent"><Pin :size="11" /> Pinned</span>
            <span v-for="s in deepLinkNotice.target_sections" :key="s" class="badge">Sec {{ s }}</span>
          </div>
          <span class="muted" style="font-size: 12.5px">{{ formatDhakaDateTime(deepLinkNotice.created_at) }}</span>
        </div>
        <h1 style="margin: 6px 0 12px; font-size: 21px">{{ deepLinkNotice.title }}</h1>
        <div class="notice-body">
          <template v-for="(seg, i) in linkifyPlainText(deepLinkNotice.body)" :key="i">
            <a v-if="seg.href" :href="seg.href" target="_blank" rel="noopener noreferrer">{{ seg.text }}</a>
            <span v-else>{{ seg.text }}</span>
          </template>
        </div>

        <div v-if="deepLinkNotice.attachment_url" class="attachment-box">
          <div class="row-wrap" style="justify-content: space-between">
            <span class="row-wrap"><Paperclip :size="15" /> {{ deepLinkNotice.attachment_original_name || 'Attachment' }}</span>
            <a
              :href="deepLinkNotice.attachment_url"
              target="_blank"
              rel="noopener noreferrer"
              class="sheet-btn sheet-btn-sm"
            >
              <ExternalLink :size="14" /> Open
            </a>
          </div>
          <img
            v-if="isImage(deepLinkNotice.attachment_content_type)"
            :src="deepLinkNotice.attachment_url"
            :alt="deepLinkNotice.attachment_original_name || 'Notice attachment'"
            class="attachment-img"
          />
        </div>
      </article>
    </template>

    <!-- Notice list view -->
    <template v-else>
      <div class="header-bar">
        <div>
          <span class="tb-kicker">ANNOUNCEMENTS</span>
          <h1 style="margin: 2px 0 0; font-size: 20px">Notice Board</h1>
        </div>
        <label class="row-wrap toggle-all">
          <input v-model="showAllSections" type="checkbox" />
          <span>Show all sections</span>
        </label>
      </div>

      <div v-if="filteredNotices.length === 0" class="empty-state">
        <h3>No notices yet</h3>
        <p style="margin: 0">
          {{ showAllSections ? 'No notices have been published yet.' : `No notices for Section ${appState.savedSection} yet.` }}
        </p>
      </div>

      <div v-else class="notice-list">
        <RouterLink
          v-for="n in filteredNotices"
          :key="n.id"
          :to="`/notices/${n.id}`"
          class="sheet-card notice-card"
          :class="{ unread: isNoticeUnread(n.id), pinned: n.pinned }"
          @click="openNotice(n)"
        >
          <div class="row-wrap" style="justify-content: space-between; margin-bottom: 4px">
            <div class="row-wrap">
              <span v-if="n.pinned" class="badge badge-accent"><Pin :size="11" /> Pinned</span>
              <span v-if="isNoticeUnread(n.id)" class="badge badge-added">Unread</span>
              <span v-for="s in n.target_sections" :key="s" class="badge">Sec {{ s }}</span>
            </div>
            <span class="muted" style="font-size: 12px">{{ formatDhakaDateTime(n.created_at) }}</span>
          </div>
          <h2 class="notice-title">{{ n.title }}</h2>
          <p class="notice-preview">
            <template v-for="(seg, i) in linkifyPlainText(n.body)" :key="i">
              <span v-if="seg.href" class="url-hint">{{ seg.text }}</span>
              <span v-else>{{ seg.text }}</span>
            </template>
          </p>
          <div v-if="n.attachment_url" class="muted row-wrap" style="font-size: 12.5px; margin-top: 6px">
            <Paperclip :size="13" /> {{ n.attachment_original_name || 'Attachment' }}
          </div>
        </RouterLink>
      </div>
    </template>
  </section>
</template>

<style scoped>
.header-bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  padding: 10px 12px;
  margin-bottom: 12px;
}

.tb-kicker {
  display: block;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.toggle-all {
  font-size: 13.5px;
  cursor: pointer;
  min-height: 44px;
}

.notice-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.notice-card {
  display: block;
  color: var(--text);
  text-decoration: none;
  border-left: 3px solid var(--border-strong);
}

.notice-card:hover {
  background: var(--surface-subtle);
  text-decoration: none;
}

.notice-card.pinned {
  border-left-color: var(--accent);
}

.notice-card.unread {
  border-left-color: var(--added);
}

.notice-title {
  margin: 4px 0 4px;
  font-size: 16px;
}

.notice-preview {
  margin: 0;
  font-size: 13.5px;
  color: var(--text-muted);
  white-space: pre-wrap;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.url-hint {
  color: var(--accent);
}

.notice-body {
  font-size: 15px;
  white-space: pre-wrap;
  word-break: break-word;
}

.attachment-box {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}

.attachment-img {
  display: block;
  max-width: 100%;
  margin-top: 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
</style>
