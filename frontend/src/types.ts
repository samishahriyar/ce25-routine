export type SectionCode = 'A' | 'B' | 'C'
export type SubsectionChoice = '1' | '2' | 'both'
export type ThemeChoice = 'system' | 'light' | 'dark'
export type BlockAudience = 'all' | 'sub1' | 'sub2'
export type BlockState = 'regular' | 'unchanged' | 'added' | 'cancelled'
export type DisplayBlockState = BlockState | 'now' | 'next' | 'finished'

export interface PeriodMeta {
  number: number
  start: string
  end: string
  label: string
}

export interface DayMeta {
  index: number
  code: string
  name: string
  short: string
  python_weekday: number
}

export interface CourseRecord {
  id: number
  code: string
  title: string
  course_type: 'theory' | 'sessional'
  version: number
  created_at: string
  updated_at: string
}

export interface RoutineBlock {
  block_id: string
  source_type: 'regular' | 'change'
  source_id: number
  change_id: number | null
  linked_change_id: number | null
  section: SectionCode
  weekday: number
  date: string | null
  start_period: number
  span: number
  course_id: number | null
  course_code: string
  course_title: string
  course_type: 'theory' | 'sessional' | 'reserved'
  label: string
  display_code: string
  audience: BlockAudience
  audience_label: string
  room: string
  start_time: string
  end_time: string
  state: BlockState
  note: string
  is_holiday_cancel: boolean
  version: number
}

export interface CTMarker {
  id: number
  course_id: number
  course_code: string
  course_title: string
  sections: SectionCode[]
  date: string
  start_time: string
  end_time: string
  duration_minutes: number | null
  effective_duration_minutes: number
  period: number
  room: string
  syllabus: string
  note: string
  status: 'scheduled' | 'cancelled'
}

export interface RegularRoutineResponse {
  section: SectionCode
  section_name: string
  days: DayMeta[]
  periods: PeriodMeta[]
  blocks: RoutineBlock[]
}

export interface WeekDayPayload {
  weekday: number
  name: string
  short: string
  date: string
  is_holiday: boolean
  holiday_note: string
  holiday_change_id: number | null
  blocks: RoutineBlock[]
  cts: CTMarker[]
}

export interface WeekRoutineResponse {
  section: SectionCode
  section_name: string
  week_start: string
  week_end: string
  term_start_date: string | null
  periods: PeriodMeta[]
  has_any_regular_slots: boolean
  days: WeekDayPayload[]
}

export interface CTRecord {
  id: number
  course: number
  course_code: string
  course_title: string
  sections: SectionCode[]
  date: string
  day_name: string
  start_time: string
  duration_minutes: number | null
  effective_duration_minutes: number
  start_iso: string
  countdown_starts_iso: string
  room: string
  syllabus: string
  note: string
  status: 'scheduled' | 'cancelled'
  is_past: boolean
  version: number
}

export interface NoticeRecord {
  id: number
  title: string
  body: string
  target_sections: SectionCode[]
  pinned: boolean
  attachment_url: string | null
  attachment_original_name: string
  attachment_content_type: string
  last_notified_at: string | null
  last_notified_by_username: string | null
  notify_in_progress: boolean
  created_by_username: string | null
  version: number
  created_at: string
  updated_at: string
}

export interface MetaResponse {
  data_version: number
  last_updated: string | null
  server_time: string
  time_zone: string
  term_start_date: string | null
  app_version: string
  firebase_enabled: boolean
  firebase_config: Record<string, string> | null
  vapid_key: string
  ct_default_duration_minutes: number
  resources: Record<string, { version: number; updated_at: string }>
}

export interface UserInfo {
  id: number
  username: string
  is_active: boolean
  is_superuser: boolean
  section_code: SectionCode | null
  subsection: number | null
  subsection_label: string | null
  must_change_password: boolean
  last_login: string | null
  active_link_expires_at?: string | null
}

export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface ActivityLogRecord {
  id: number
  username: string | null
  created_at: string
  action: string
  model_name: string
  object_id: string
  summary: string
  before: Record<string, any> | null
  after: Record<string, any> | null
  reverted_at: string | null
  reverted_by_username: string | null
  can_undo: boolean
}
