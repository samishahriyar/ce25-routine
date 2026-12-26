<script setup lang="ts">
import { ref } from 'vue'
import type { SectionCode, SubsectionChoice } from '@/types'
import { saveStudentPreferences } from '@/stores/app'

const section = ref<SectionCode>('A')
const subsection = ref<SubsectionChoice>('both')

function confirm() {
  saveStudentPreferences(section.value, subsection.value, { fromSetup: true })
}
</script>

<template>
  <div class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="setup-title">
    <div class="modal-panel setup-panel">
      <div class="title-block-mini">
        <div class="tb-top">BUET · CIVIL ENGINEERING · BATCH '25</div>
        <h2 id="setup-title">Welcome to CE'25 Routine</h2>
      </div>
      <p class="muted" style="margin: 10px 0 14px">
        Choose your section and subsection once. It is saved on this device and you can change it anytime in Settings.
      </p>

      <div class="field-group">
        <span class="field-label">Section</span>
        <div class="choice-row">
          <button
            v-for="s in (['A', 'B', 'C'] as SectionCode[])"
            :key="s"
            type="button"
            class="sheet-btn choice-btn"
            :class="{ 'sheet-btn-primary': section === s }"
            @click="section = s"
          >
            Section {{ s }}
          </button>
        </div>
      </div>

      <div class="field-group">
        <span class="field-label">Subsection (for sessionals)</span>
        <div class="choice-row">
          <button
            type="button"
            class="sheet-btn choice-btn"
            :class="{ 'sheet-btn-primary': subsection === '1' }"
            @click="subsection = '1'"
          >
            {{ section }}1
          </button>
          <button
            type="button"
            class="sheet-btn choice-btn"
            :class="{ 'sheet-btn-primary': subsection === '2' }"
            @click="subsection = '2'"
          >
            {{ section }}2
          </button>
          <button
            type="button"
            class="sheet-btn choice-btn"
            :class="{ 'sheet-btn-primary': subsection === 'both' }"
            @click="subsection = 'both'"
          >
            Both
          </button>
        </div>
      </div>

      <button type="button" class="sheet-btn sheet-btn-primary" style="width: 100%; margin-top: 8px" @click="confirm">
        Save & View Routine
      </button>
    </div>
  </div>
</template>

<style scoped>
.title-block-mini {
  border: 1px solid var(--border-strong);
  padding: 10px 12px;
  background: var(--surface-subtle);
}

.tb-top {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.title-block-mini h2 {
  margin: 2px 0 0;
  font-size: 19px;
}

.choice-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.choice-btn {
  width: 100%;
}
</style>
