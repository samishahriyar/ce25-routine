<script setup lang="ts">
import { ref } from 'vue'
import { Search } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { SectionCode } from '@/types'
import { crState } from '@/stores/cr'
import { formatTime12h, getDhakaClock, PERIOD_DEFAULTS } from '@/utils/time'

const date = ref(getDhakaClock().dateStr)
const sections = ref<SectionCode[]>([crState.editingSection])
const subsection = ref<'all' | 'sub1' | 'sub2'>('all')
const windowStart = ref(1)
const windowEnd = ref(9)
const minSpan = ref(1)
const ignoreLabels = ref(true)
const result = ref<any>(null)
const error = ref('')
const loading = ref(false)

function toggleSec(s: SectionCode) {
  if (sections.value.includes(s)) sections.value = sections.value.filter((x) => x !== s)
  else sections.value = [...sections.value, s]
}

async function calculate() {
  if (!sections.value.length) {
    error.value = 'Select at least one section.'
    return
  }
  error.value = ''
  loading.value = true
  try {
    const qs = new URLSearchParams({
      date: date.value,
      sections: sections.value.join(','),
      subsection: subsection.value,
      window_start: String(windowStart.value),
      window_end: String(windowEnd.value),
      min_span: String(minSpan.value),
      ignore_labels: ignoreLabels.value ? '1' : '0',
    })
    const res = await apiFetch<any>(`/routine/free-slots/?${qs.toString()}`)
    result.value = res.data
  } catch (err: any) {
    error.value = err?.message || 'Could not calculate free slots.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div>
    <div class="sheet-card" style="margin-bottom: 12px">
      <div class="row-wrap">
        <div class="field-group" style="flex: 1; min-width: 150px">
          <label class="field-label">Date</label>
          <input v-model="date" type="date" class="sheet-input" />
        </div>
        <div class="field-group" style="flex: 1; min-width: 180px">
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
              {{ s }}
            </button>
          </div>
        </div>
      </div>

      <div class="row-wrap">
        <div class="field-group" style="flex: 1; min-width: 150px">
          <label class="field-label">Target Audience</label>
          <select v-model="subsection" class="sheet-select">
            <option value="all">Whole section(s)</option>
            <option value="sub1">Subsection 1 only</option>
            <option value="sub2">Subsection 2 only</option>
          </select>
        </div>
        <div class="field-group" style="flex: 1; min-width: 140px">
          <label class="field-label">Needed Span</label>
          <select v-model.number="minSpan" class="sheet-select">
            <option :value="1">1 period (CT / theory)</option>
            <option :value="2">2 consecutive periods</option>
            <option :value="3">3 consecutive (sessional)</option>
          </select>
        </div>
      </div>

      <div class="row-wrap">
        <div class="field-group" style="flex: 1; min-width: 140px">
          <label class="field-label">Window Start</label>
          <select v-model.number="windowStart" class="sheet-select">
            <option v-for="p in PERIOD_DEFAULTS" :key="p.number" :value="p.number">P{{ p.number }} ({{ p.label }})</option>
          </select>
        </div>
        <div class="field-group" style="flex: 1; min-width: 140px">
          <label class="field-label">Window End</label>
          <select v-model.number="windowEnd" class="sheet-select">
            <option v-for="p in PERIOD_DEFAULTS" :key="p.number" :value="p.number">P{{ p.number }} ({{ p.label }})</option>
          </select>
        </div>
      </div>

      <label class="row-wrap" style="margin-bottom: 12px; cursor: pointer; font-size: 13.5px">
        <input v-model="ignoreLabels" type="checkbox" />
        <span>Treat ordinary labels (e.g., Reserved for CT) as free</span>
      </label>

      <button type="button" class="sheet-btn sheet-btn-primary" :disabled="loading" @click="calculate">
        <Search :size="15" /> {{ loading ? 'Checking...' : 'Find Free Slots' }}
      </button>
    </div>

    <div v-if="error" class="banner banner-error">{{ error }}</div>

    <div v-if="result" class="sheet-card">
      <div class="banner banner-warning">
        <strong>{{ result.disclaimer }}</strong>
      </div>
      <h3 style="margin: 0 0 8px; font-size: 16px">
        {{ result.day_name }}, {{ result.date }}
      </h3>
      <p v-if="result.is_off_day" class="muted">Thursday and Friday are off days.</p>
      <template v-else>
        <div v-if="result.free_windows.length === 0" class="empty-state" style="padding: 18px">
          No matching free windows found for the selected constraints.
        </div>
        <div v-else class="row-wrap">
          <div v-for="w in result.free_windows" :key="`${w.start_period}-${w.end_period}`" class="slot-chip">
            <strong>
              P{{ w.start_period }}<template v-if="w.span > 1">-P{{ w.end_period }}</template>
            </strong>
            <span>{{ formatTime12h(w.start_time, true) }} – {{ formatTime12h(w.end_time, true) }}</span>
            <small v-if="w.labels?.length" style="font-size: 11px; opacity: 0.85">{{ w.labels.join(', ') }}</small>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.slot-chip {
  display: flex;
  flex-direction: column;
  padding: 8px 12px;
  background: var(--added-bg);
  border: 1px solid var(--added);
  color: var(--added);
  border-radius: var(--radius);
  font-size: 13.5px;
}
</style>
