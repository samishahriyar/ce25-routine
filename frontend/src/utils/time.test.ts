import { describe, expect, it } from 'vitest'
import {
  computeBlockTemporalStatus,
  computeCtCountdown,
  currentWeekSaturdayYmd,
  getDhakaClock,
  isBlockVisibleForSubsection,
  linkifyPlainText,
  rawWeekSaturdayYmd,
} from './time'
import type { RoutineBlock } from '@/types'

describe('Asia/Dhaka week boundaries', () => {
  it('keeps Sat-Wed in the same week', () => {
    expect(rawWeekSaturdayYmd('2026-12-26')).toBe('2026-12-26')
    expect(rawWeekSaturdayYmd('2026-12-28')).toBe('2026-12-26')
    expect(rawWeekSaturdayYmd('2026-12-30')).toBe('2026-12-26')
  })

  it('advances Thursday and Friday to the coming Saturday', () => {
    expect(rawWeekSaturdayYmd('2026-12-31')).toBe('2027-01-02')
    expect(rawWeekSaturdayYmd('2027-01-01')).toBe('2027-01-02')
  })

  it('clamps before term start date to Week 1', () => {
    expect(currentWeekSaturdayYmd('2026-12-26', '2027-01-09')).toBe('2027-01-09')
    expect(currentWeekSaturdayYmd('2027-01-09', '2027-01-09')).toBe('2027-01-09')
  })
})

describe('CT 24-hour countdown boundary', () => {
  it('shows countdown starting at exactly 24h before CT', () => {
    const startIso = '2027-01-10T09:00:00+06:00'
    const targetMs = new Date(startIso).getTime()

    // 24h + 1s before -> hidden
    expect(computeCtCountdown(startIso, 'scheduled', targetMs - (24 * 3600 + 1) * 1000).show).toBe(false)
    // Exactly 24h before -> visible
    const at24 = computeCtCountdown(startIso, 'scheduled', targetMs - 24 * 3600 * 1000)
    expect(at24.show).toBe(true)
    expect(at24.label).toBe('24h 00m 00s')
    // 1h 5m 10s before -> visible
    const near = computeCtCountdown(startIso, 'scheduled', targetMs - (3600 + 300 + 10) * 1000)
    expect(near.label).toBe('01h 05m 10s')
    // Cancelled -> never shows countdown
    expect(computeCtCountdown(startIso, 'cancelled', targetMs - 10000).show).toBe(false)
    // Past -> hidden
    expect(computeCtCountdown(startIso, 'scheduled', targetMs + 1000).show).toBe(false)
  })
})

describe('Block visibility and temporal status', () => {
  const baseBlock: RoutineBlock = {
    block_id: 'b1',
    source_type: 'regular',
    source_id: 1,
    change_id: null,
    linked_change_id: null,
    section: 'A',
    weekday: 0,
    date: '2026-12-26',
    start_period: 1,
    span: 1,
    course_id: 1,
    course_code: 'TST 101',
    course_title: 'Test',
    course_type: 'theory',
    label: '',
    display_code: 'TST 101',
    audience: 'sub1',
    audience_label: 'A1',
    room: '101',
    start_time: '08:00',
    end_time: '08:50',
    state: 'unchanged',
    note: '',
    is_holiday_cancel: false,
    version: 1,
  }

  it('hides the other subsection sessionals', () => {
    expect(isBlockVisibleForSubsection(baseBlock, '1')).toBe(true)
    expect(isBlockVisibleForSubsection(baseBlock, 'both')).toBe(true)
    expect(isBlockVisibleForSubsection(baseBlock, '2')).toBe(false)
  })

  it('computes Now, Next, Finished, and keeps cancelled/added labels after finish', () => {
    const nowClk = getDhakaClock(new Date('2026-12-26T08:15:00+06:00').getTime())
    expect(computeBlockTemporalStatus(baseBlock, nowClk, null).displayState).toBe('now')

    const beforeClk = getDhakaClock(new Date('2026-12-26T07:50:00+06:00').getTime())
    expect(computeBlockTemporalStatus(baseBlock, beforeClk, 'b1').displayState).toBe('next')

    const afterClk = getDhakaClock(new Date('2026-12-26T10:00:00+06:00').getTime())
    expect(computeBlockTemporalStatus(baseBlock, afterClk, null).displayState).toBe('finished')

    const cancelledAfter = computeBlockTemporalStatus({ ...baseBlock, state: 'cancelled' }, afterClk, null)
    expect(cancelledAfter.isPast).toBe(true)
    expect(cancelledAfter.displayState).toBe('cancelled')

    const addedAfter = computeBlockTemporalStatus({ ...baseBlock, state: 'added' }, afterClk, null)
    expect(addedAfter.isPast).toBe(true)
    expect(addedAfter.displayState).toBe('added')

    // Ordinary labels (course_id: null) never show Now / Next / Finished badges
    const ordinaryLabel: RoutineBlock = { ...baseBlock, course_id: null, course_type: 'reserved', label: 'Reserved for CT' }
    expect(computeBlockTemporalStatus(ordinaryLabel, nowClk, 'b1').isNow).toBe(false)
    expect(computeBlockTemporalStatus(ordinaryLabel, beforeClk, 'b1').isNext).toBe(false)
    expect(computeBlockTemporalStatus(ordinaryLabel, afterClk, null).isPast).toBe(false)
  })
})

describe('Notice plain-text linkifier', () => {
  it('detects https links without creating HTML', () => {
    const segs = linkifyPlainText('Read https://example.com/a.pdf, please.')
    expect(segs).toEqual([
      { text: 'Read ' },
      { text: 'https://example.com/a.pdf', href: 'https://example.com/a.pdf' },
      { text: ', please.' },
    ])
  })
})
