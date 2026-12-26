import { reactive } from 'vue'
import { apiFetch } from '@/api/client'
import type { CourseRecord, RegularRoutineResponse, SectionCode } from '@/types'
import { appState } from './app'

export const crState = reactive({
  editingSection: 'A' as SectionCode,
  courses: [] as CourseRecord[],
  regularRoutine: null as RegularRoutineResponse | null,
  loading: false,
})

export function initCrSection() {
  if (appState.user?.section_code) {
    crState.editingSection = appState.user.section_code
  }
}

export async function loadCrData() {
  crState.loading = true
  try {
    const [cRes, rRes] = await Promise.all([
      apiFetch<CourseRecord[]>('/courses/'),
      apiFetch<RegularRoutineResponse>(`/routine/regular/?section=${crState.editingSection}`),
    ])
    crState.courses = cRes.data || []
    crState.regularRoutine = rRes.data
  } finally {
    crState.loading = false
  }
}

export async function setCrEditingSection(sec: SectionCode) {
  crState.editingSection = sec
  await loadCrData()
}
