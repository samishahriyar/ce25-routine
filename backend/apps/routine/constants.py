from datetime import date, time, timedelta

DAYS = [
    {"index": 0, "code": "SAT", "name": "Saturday", "short": "Sat", "python_weekday": 5},
    {"index": 1, "code": "SUN", "name": "Sunday", "short": "Sun", "python_weekday": 6},
    {"index": 2, "code": "MON", "name": "Monday", "short": "Mon", "python_weekday": 0},
    {"index": 3, "code": "TUE", "name": "Tuesday", "short": "Tue", "python_weekday": 1},
    {"index": 4, "code": "WED", "name": "Wednesday", "short": "Wed", "python_weekday": 2},
]

PYTHON_WEEKDAY_TO_GRID = {d["python_weekday"]: d["index"] for d in DAYS}
GRID_TO_DAY_NAME = {d["index"]: d["name"] for d in DAYS}
GRID_TO_DAY_SHORT = {d["index"]: d["short"] for d in DAYS}

PERIODS = [
    {"number": 1, "start": "08:00", "end": "08:50", "label": "8:00-8:50"},
    {"number": 2, "start": "09:00", "end": "09:50", "label": "9:00-9:50"},
    {"number": 3, "start": "10:00", "end": "10:50", "label": "10:00-10:50"},
    {"number": 4, "start": "11:00", "end": "11:50", "label": "11:00-11:50"},
    {"number": 5, "start": "12:00", "end": "12:50", "label": "12:00-12:50"},
    {"number": 6, "start": "13:00", "end": "13:50", "label": "1:00-1:50"},
    {"number": 7, "start": "14:00", "end": "14:50", "label": "2:00-2:50"},
    {"number": 8, "start": "15:00", "end": "15:50", "label": "3:00-3:50"},
    {"number": 9, "start": "16:00", "end": "16:50", "label": "4:00-4:50"},
]

PERIOD_BY_NUM = {p["number"]: p for p in PERIODS}


def _parse_hhmm(value: str) -> time:
    h, m = value.split(":")
    return time(int(h), int(m))


def times_for_period_span(start_period: int, span: int) -> tuple[time, time]:
    end_period = min(9, start_period + span - 1)
    return (
        _parse_hhmm(PERIOD_BY_NUM[start_period]["start"]),
        _parse_hhmm(PERIOD_BY_NUM[end_period]["end"]),
    )


def format_time_12h_compact(t: time | None) -> str:
    if t is None:
        return ""
    h = t.hour % 12 or 12
    return f"{h}:{t.minute:02d}"


def python_weekday_to_grid(py_wd: int) -> int | None:
    return PYTHON_WEEKDAY_TO_GRID.get(py_wd)


def raw_week_saturday(d: date) -> date:
    """Map any date to its Sat-Wed routine week start (Saturday).

    Thursday (3) and Friday (4) roll forward to the coming Saturday.
    Saturday (5), Sunday (6), Monday (0), Tuesday (1), Wednesday (2) roll back to that week's Saturday.
    """
    py_wd = d.weekday()
    if py_wd == 3:  # Thursday
        return d + timedelta(days=2)
    if py_wd == 4:  # Friday
        return d + timedelta(days=1)
    # Sat=5->0, Sun=6->1, Mon=0->2, Tue=1->3, Wed=2->4
    days_since_sat = (py_wd + 2) % 7
    return d - timedelta(days=days_since_sat)


def current_week_saturday(today: date, term_start_date: date | None = None) -> date:
    sat = raw_week_saturday(today)
    if term_start_date is not None:
        term_sat = raw_week_saturday(term_start_date)
        if sat < term_sat:
            return term_sat
    return sat


def normalize_requested_week(requested: date | None, today: date, term_start_date: date | None = None) -> date:
    if requested is None:
        return current_week_saturday(today, term_start_date)
    sat = raw_week_saturday(requested)
    if term_start_date is not None:
        term_sat = raw_week_saturday(term_start_date)
        if sat < term_sat:
            return term_sat
    return sat


def times_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    return start_a < end_b and start_b < end_a


def periods_overlap(start_a: int, span_a: int, start_b: int, span_b: int) -> bool:
    end_a = start_a + span_a - 1
    end_b = start_b + span_b - 1
    return start_a <= end_b and start_b <= end_a


def audiences_overlap(aud_a: str, aud_b: str) -> bool:
    if aud_a == "all" or aud_b == "all":
        return True
    return aud_a == aud_b


def audience_label(section_code: str, audience: str) -> str:
    if audience == "sub1":
        return f"{section_code}1"
    if audience == "sub2":
        return f"{section_code}2"
    return section_code
