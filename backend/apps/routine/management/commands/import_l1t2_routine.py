"""Import BUET CE'25 Level-1 Term-2 base regular routine (no teachers, afternoon sessionals 2:00-5:00)."""
from datetime import date, time

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.academics.models import Course, Section
from apps.core.models import ActivityLog, AppSettings, ResourceVersion
from apps.notices.models import CT, Notice
from apps.routine.constants import times_for_period_span
from apps.routine.models import RoutineChange, RoutineSlot
from apps.routine.services import find_regular_slot_conflicts
from apps.core.utils import bump_resource_version, ensure_resource_versions

TERM_START_DATE = date(2027, 1, 2)

COURSES = [
    ("MATH 139", "theory"),
    ("PHY 151", "theory"),
    ("EEE 165", "theory"),
    ("HUM 185", "theory"),
    ("CE 103", "theory"),
    ("CE 102", "sessional"),
    ("HUM 274", "sessional"),
    ("SHOP 132", "sessional"),
]

ROOM_A = "Room 307, Civil Engg. Bldg"
ROOM_B = "Room 308, Civil Engg. Bldg"
ROOM_C = "Room 309, Civil Engg. Bldg"
ROOM_CE102 = "Computer Lab, Rm 303/304, Civil Engineering Building"
ROOM_SHOP = "Carpentry / Machine / Welding Shop"
ROOM_TBA = ""  # Left blank; CR adds once the department assigns the room

T_1100 = time(11, 0)
T_1330 = time(13, 30)
T_1400 = time(14, 0)
T_1700 = time(17, 0)

# Tuple format: (weekday, start_period, span, course_code_or_None, label, audience, room, start_time_or_None, end_time_or_None)
# Weekdays: 0=Saturday, 1=Sunday, 2=Monday, 3=Tuesday, 4=Wednesday
# Afternoon sessionals (P7-P9) use 14:00-17:00 (2:00-5:00 PM) per user instruction.
SLOTS_BY_SECTION = {
    "A": [
        # Saturday
        (0, 1, 1, None, "Reserved for CT", "all", "", None, None),
        (0, 2, 1, "HUM 185", "", "all", ROOM_A, None, None),
        (0, 3, 1, "MATH 139", "", "all", ROOM_A, None, None),
        (0, 4, 3, "CE 102", "", "sub1", ROOM_CE102, T_1100, T_1330),
        (0, 7, 3, "SHOP 132", "", "all", ROOM_SHOP, T_1400, T_1700),
        # Sunday
        (1, 1, 1, "PHY 151", "", "all", ROOM_A, None, None),
        (1, 2, 1, "CE 103", "", "all", ROOM_A, None, None),
        (1, 3, 1, "EEE 165", "", "all", ROOM_A, None, None),
        # Monday
        (2, 1, 1, "HUM 185", "", "all", ROOM_A, None, None),
        (2, 2, 1, "PHY 151", "", "all", ROOM_A, None, None),
        (2, 3, 1, "EEE 165", "", "all", ROOM_A, None, None),
        (2, 7, 3, "CE 102", "", "sub2", ROOM_CE102, T_1400, T_1700),
        # Tuesday
        (3, 1, 1, "MATH 139", "", "all", ROOM_A, None, None),
        (3, 2, 1, "EEE 165", "", "all", ROOM_A, None, None),
        (3, 3, 1, "PHY 151", "", "all", ROOM_A, None, None),
        (3, 4, 1, "CE 103", "", "all", ROOM_A, None, None),
        (3, 7, 3, "HUM 274", "", "sub1", ROOM_TBA, T_1400, T_1700),
        # Wednesday
        (4, 1, 1, "MATH 139", "", "all", ROOM_A, None, None),
        (4, 2, 1, "CE 103", "", "all", ROOM_A, None, None),
        (4, 4, 3, "HUM 274", "", "sub2", ROOM_TBA, T_1100, T_1330),
    ],
    "B": [
        # Saturday
        (0, 1, 1, None, "Reserved for CT", "all", "", None, None),
        (0, 2, 1, "PHY 151", "", "all", ROOM_B, None, None),
        (0, 3, 1, "EEE 165", "", "all", ROOM_B, None, None),
        # Sunday
        (1, 1, 1, "MATH 139", "", "all", ROOM_B, None, None),
        (1, 2, 1, "CE 103", "", "all", ROOM_B, None, None),
        (1, 3, 1, "EEE 165", "", "all", ROOM_B, None, None),
        (1, 4, 3, "CE 102", "", "sub1", ROOM_CE102, T_1100, T_1330),
        (1, 7, 3, "CE 102", "", "sub2", ROOM_CE102, T_1400, T_1700),
        # Monday
        (2, 1, 1, "HUM 185", "", "all", ROOM_B, None, None),
        (2, 2, 1, "PHY 151", "", "all", ROOM_B, None, None),
        (2, 3, 1, "EEE 165", "", "all", ROOM_B, None, None),
        (2, 7, 3, "HUM 274", "", "sub1", ROOM_TBA, T_1400, T_1700),
        # Tuesday
        (3, 1, 1, "MATH 139", "", "all", ROOM_B, None, None),
        (3, 2, 1, "HUM 185", "", "all", ROOM_B, None, None),
        (3, 3, 1, "CE 103", "", "all", ROOM_B, None, None),
        (3, 4, 3, "HUM 274", "", "sub2", ROOM_TBA, T_1100, T_1330),
        # Wednesday
        (4, 1, 1, "PHY 151", "", "all", ROOM_B, None, None),
        (4, 2, 1, "MATH 139", "", "all", ROOM_B, None, None),
        (4, 3, 1, "CE 103", "", "all", ROOM_B, None, None),
        (4, 4, 3, "SHOP 132", "", "all", ROOM_SHOP, T_1100, T_1330),
    ],
    "C": [
        # Saturday
        (0, 1, 1, None, "Reserved for CT", "all", "", None, None),
        (0, 2, 1, "PHY 151", "", "all", ROOM_C, None, None),
        (0, 3, 1, "EEE 165", "", "all", ROOM_C, None, None),
        (0, 4, 3, "SHOP 132", "", "all", ROOM_SHOP, T_1100, T_1330),
        # Sunday
        (1, 1, 1, "PHY 151", "", "all", ROOM_C, None, None),
        (1, 3, 1, "EEE 165", "", "all", ROOM_C, None, None),
        (1, 4, 1, "CE 103", "", "all", ROOM_C, None, None),
        (1, 7, 3, "HUM 274", "", "sub2", ROOM_TBA, T_1400, T_1700),
        # Monday
        (2, 1, 1, "MATH 139", "", "all", ROOM_C, None, None),
        (2, 2, 1, "HUM 185", "", "all", ROOM_C, None, None),
        (2, 3, 1, "EEE 165", "", "all", ROOM_C, None, None),
        (2, 4, 3, "HUM 274", "", "sub1", ROOM_TBA, T_1100, T_1330),
        # Tuesday
        (3, 1, 1, "PHY 151", "", "all", ROOM_C, None, None),
        (3, 2, 1, "MATH 139", "", "all", ROOM_C, None, None),
        (3, 3, 1, "CE 103", "", "all", ROOM_C, None, None),
        (3, 4, 3, "CE 102", "", "sub1", ROOM_CE102, T_1100, T_1330),
        # Wednesday
        (4, 1, 1, "MATH 139", "", "all", ROOM_C, None, None),
        (4, 2, 1, "HUM 185", "", "all", ROOM_C, None, None),
        (4, 4, 1, "CE 103", "", "all", ROOM_C, None, None),
        (4, 7, 3, "CE 102", "", "sub2", ROOM_CE102, T_1400, T_1700),
    ],
}


class Command(BaseCommand):
    help = "Import BUET CE'25 Level-1 Term-2 base regular routine (Sections A, B, C)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Remove all edits (changes, CTs, notices, activity logs, old/soft-deleted slots & courses) and restore base routine only, keeping user accounts intact.",
        )

    def handle(self, *args, **options):
        reset = options["reset"]
        created_courses = 0
        created_slots = 0
        skipped_slots = 0
        warnings = []

        with transaction.atomic():
            if reset:
                for notice in Notice.all_objects.all():
                    if notice.attachment:
                        notice.attachment.delete(save=False)
                Notice.all_objects.all().delete()
                CT.all_objects.all().delete()
                RoutineChange.all_objects.all().delete()
                RoutineSlot.all_objects.all().delete()
                Course.all_objects.all().delete()
                ActivityLog.objects.all().delete()
                ResourceVersion.objects.filter(name__in=["teachers", "course_teachers"]).delete()

            sections = {}
            for order, code in enumerate(("A", "B", "C"), start=1):
                sec, _ = Section.objects.get_or_create(
                    code=code, defaults={"name": f"Section {code}", "order": order}
                )
                sections[code] = sec

            courses = {}
            for code, ctype in COURSES:
                obj, created = Course.objects.get_or_create(
                    code=code,
                    is_deleted=False,
                    defaults={"title": "", "course_type": ctype, "version": 1},
                )
                if created:
                    created_courses += 1
                courses[code] = obj

            for sec_code, rows in SLOTS_BY_SECTION.items():
                sec = sections[sec_code]
                for wd, start_p, span, c_code, label, audience, room, st_override, et_override in rows:
                    course = courses[c_code] if c_code else None
                    default_st, default_et = times_for_period_span(start_p, span)
                    st = st_override or default_st
                    et = et_override or default_et

                    exists = RoutineSlot.objects.filter(
                        section=sec,
                        weekday=wd,
                        start_period=start_p,
                        span=span,
                        course=course,
                        label=label,
                        audience=audience,
                    ).exists()
                    if exists:
                        skipped_slots += 1
                        continue

                    errs, warns = find_regular_slot_conflicts(
                        section=sec,
                        weekday=wd,
                        start_period=start_p,
                        span=span,
                        audience=audience,
                        room=room,
                        start_time=st,
                        end_time=et,
                        is_label_only=course is None,
                    )
                    if errs:
                        raise RuntimeError(f"Conflict in Sec {sec_code} day {wd} P{start_p}: {errs}")
                    warnings.extend(warns)

                    RoutineSlot.objects.create(
                        section=sec,
                        weekday=wd,
                        start_period=start_p,
                        span=span,
                        course=course,
                        label=label,
                        audience=audience,
                        room=room,
                        start_time=st,
                        end_time=et,
                        version=1,
                    )
                    created_slots += 1

            solo = AppSettings.get_solo()
            solo.term_start_date = TERM_START_DATE
            solo.save()

            ensure_resource_versions()
            bump_resource_version(
                "courses", "routine_regular", "routine_changes", "cts", "notices", "settings"
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Done (reset={reset}): created {created_courses} courses, "
                f"{created_slots} base routine blocks ({skipped_slots} skipped). "
                f"term_start_date={TERM_START_DATE}."
            )
        )
        for w in warnings:
            self.stdout.write(self.style.WARNING(f"Room warning: {w}"))
