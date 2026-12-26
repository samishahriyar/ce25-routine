<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { Bell, BellOff, HelpCircle, Shield } from 'lucide-vue-next'
import type { SectionCode, SubsectionChoice, ThemeChoice } from '@/types'
import {
  applyTheme,
  appState,
  saveStudentPreferences,
  showToast,
  startTour,
} from '@/stores/app'
import { disableNotifications, enableNotifications, getIosInstallHint, testNotificationAlert } from '@/utils/push'
import { formatDhakaDateTime } from '@/utils/time'

const section = ref<SectionCode>(appState.savedSection)
const subsection = ref<SubsectionChoice>(appState.savedSubsection)
const pushBusy = ref(false)
const pushMsg = ref('')
const iosHint = computed(() => getIosInstallHint())

function saveSection() {
  saveStudentPreferences(section.value, subsection.value)
  showToast(`Saved Section ${section.value}${subsection.value === 'both' ? '' : subsection.value}.`, 'success')
}

async function onEnablePush() {
  pushBusy.value = true
  pushMsg.value = ''
  try {
    const res = await enableNotifications()
    pushMsg.value = res.message
    showToast(res.message, res.ok ? 'success' : 'warning')
  } catch (err: any) {
    pushMsg.value = err?.message || 'Could not enable notifications.'
    showToast(pushMsg.value, 'error')
  } finally {
    pushBusy.value = false
  }
}

async function onDisablePush() {
  pushBusy.value = true
  pushMsg.value = ''
  try {
    const res = await disableNotifications()
    pushMsg.value = res.message
    showToast(res.message, res.ok ? 'info' : 'warning')
  } finally {
    pushBusy.value = false
  }
}

async function onTestAlert() {
  pushBusy.value = true
  pushMsg.value = ''
  try {
    const res = await testNotificationAlert()
    pushMsg.value = res.message
  } finally {
    pushBusy.value = false
  }
}
</script>

<template>
  <section style="max-width: 680px; margin: 0 auto">
    <div class="sheet-card" style="margin-bottom: 12px">
      <span class="tb-kicker">PREFERENCES</span>
      <h1 style="margin: 2px 0 0; font-size: 20px">Settings</h1>
    </div>

    <!-- Section & Subsection -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <h2 class="sec-h">Section & Subsection</h2>
      <div class="field-group">
        <span class="field-label">Section</span>
        <div class="choice-grid">
          <button
            v-for="s in (['A', 'B', 'C'] as SectionCode[])"
            :key="s"
            type="button"
            class="sheet-btn"
            :class="{ 'sheet-btn-primary': section === s }"
            @click="section = s"
          >
            Section {{ s }}
          </button>
        </div>
      </div>
      <div class="field-group">
        <span class="field-label">Subsection</span>
        <div class="choice-grid">
          <button
            type="button"
            class="sheet-btn"
            :class="{ 'sheet-btn-primary': subsection === '1' }"
            @click="subsection = '1'"
          >
            {{ section }}1
          </button>
          <button
            type="button"
            class="sheet-btn"
            :class="{ 'sheet-btn-primary': subsection === '2' }"
            @click="subsection = '2'"
          >
            {{ section }}2
          </button>
          <button
            type="button"
            class="sheet-btn"
            :class="{ 'sheet-btn-primary': subsection === 'both' }"
            @click="subsection = 'both'"
          >
            Both
          </button>
        </div>
      </div>
      <button type="button" class="sheet-btn sheet-btn-primary" @click="saveSection">
        Save Section
      </button>
    </div>

    <!-- Theme -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <h2 class="sec-h">Theme</h2>
      <div class="choice-grid">
        <button
          v-for="t in (['system', 'light', 'dark'] as ThemeChoice[])"
          :key="t"
          type="button"
          class="sheet-btn"
          :class="{ 'sheet-btn-primary': appState.theme === t }"
          style="text-transform: capitalize"
          @click="applyTheme(t)"
        >
          {{ t }}
        </button>
      </div>
    </div>

    <!-- Push Notifications -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <h2 class="sec-h">Notifications</h2>
      <p class="muted" style="margin: 0 0 10px; font-size: 13.5px">
        Get alerted when a CR taps Notify on a notice for Section {{ appState.savedSection }}. No background polling.
      </p>

      <div v-if="iosHint" class="banner banner-warning">
        {{ iosHint }}
      </div>
      <div v-else-if="appState.meta && !appState.meta.firebase_enabled" class="banner banner-accent">
        Web push is not configured on this server yet. You can still read all notices on the Notice Board.
      </div>
      <div v-if="pushMsg" class="banner" style="margin-top: 8px">{{ pushMsg }}</div>

      <div class="row-wrap" style="margin-top: 10px">
        <button
          v-if="!appState.pushEnabled"
          type="button"
          class="sheet-btn sheet-btn-primary"
          :disabled="pushBusy"
          @click="onEnablePush"
        >
          <Bell :size="16" /> {{ pushBusy ? 'Enabling...' : 'Enable notifications' }}
        </button>
        <button
          v-else
          type="button"
          class="sheet-btn sheet-btn-danger"
          :disabled="pushBusy"
          @click="onDisablePush"
        >
          <BellOff :size="16" /> {{ pushBusy ? 'Disabling...' : 'Disable notifications' }}
        </button>
        <button
          v-if="appState.pushEnabled"
          type="button"
          class="sheet-btn"
          :disabled="pushBusy"
          @click="onTestAlert"
        >
          <Bell :size="16" /> Test popup & sound
        </button>
      </div>
    </div>

    <!-- Data Updates -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <h2 class="sec-h">Data & Offline Cache</h2>
      <p class="muted" style="margin: 0; font-size: 13.5px">
        Last updated (Asia/Dhaka): <strong>{{ formatDhakaDateTime(appState.lastUpdated) }}</strong>
      </p>
    </div>

    <!-- Site Tour -->
    <div class="sheet-card" style="margin-bottom: 12px">
      <div class="row-wrap" style="justify-content: space-between">
        <div>
          <strong>Site Tour</strong>
          <div class="muted" style="font-size: 13px">Quick walkthrough of where everything lives.</div>
        </div>
        <button type="button" class="sheet-btn" @click="startTour">
          <HelpCircle :size="15" /> Take site tour
        </button>
      </div>
    </div>

    <!-- CR Panel link -->
    <div class="sheet-card">
      <div class="row-wrap" style="justify-content: space-between">
        <div>
          <strong>Class Representative?</strong>
          <div class="muted" style="font-size: 13px">Edit routines, CTs, notices, and courses.</div>
        </div>
        <RouterLink to="/cr" class="sheet-btn">
          <Shield :size="15" /> Open CR Panel
        </RouterLink>
      </div>
    </div>
  </section>
</template>

<style scoped>
.tb-kicker {
  display: block;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.sec-h {
  margin: 0 0 10px;
  font-size: 16px;
}

.choice-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.choice-grid > .sheet-btn {
  min-width: 0;
  padding: 0 6px;
  font-size: 13px;
}
</style>
