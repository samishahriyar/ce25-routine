<script setup lang="ts">
defineProps<{
  title: string
  message: string
  confirmLabel?: string
  danger?: boolean
}>()
const emit = defineEmits<{
  (e: 'confirm'): void
  (e: 'cancel'): void
}>()
</script>

<template>
  <div class="modal-backdrop" role="alertdialog" aria-modal="true" :aria-label="title" @click.self="emit('cancel')">
    <div class="modal-panel" style="max-width: 440px">
      <div class="modal-header">
        <h3>{{ title }}</h3>
      </div>
      <p style="margin: 0 0 16px">{{ message }}</p>
      <div class="row-wrap" style="justify-content: flex-end">
        <button type="button" class="sheet-btn" @click="emit('cancel')">Cancel</button>
        <button
          type="button"
          class="sheet-btn"
          :class="danger ? 'sheet-btn-danger' : 'sheet-btn-primary'"
          @click="emit('confirm')"
        >
          {{ confirmLabel || 'Confirm' }}
        </button>
      </div>
    </div>
  </div>
</template>
