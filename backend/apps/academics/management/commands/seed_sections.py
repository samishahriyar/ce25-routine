from django.core.management.base import BaseCommand

from apps.academics.models import Section, Subsection
from apps.core.utils import ensure_resource_versions


class Command(BaseCommand):
    help = "Seed only Sections A, B, C and subsections 1, 2 (no courses, teachers, slots, CTs, or notices)."

    def handle(self, *args, **options):
        created_sections = 0
        created_subsections = 0
        for order, code in enumerate(["A", "B", "C"], start=1):
            section, created = Section.objects.get_or_create(
                code=code,
                defaults={"name": f"Section {code}", "order": order},
            )
            if created:
                created_sections += 1
            for num in (1, 2):
                _, sub_created = Subsection.objects.get_or_create(
                    section=section,
                    number=num,
                    defaults={"label": f"{code}{num}"},
                )
                if sub_created:
                    created_subsections += 1
        ensure_resource_versions()
        self.stdout.write(
            self.style.SUCCESS(
                f"Sections ready (created {created_sections} sections, {created_subsections} subsections). "
                "No courses, teachers, routine blocks, CTs, or notices were added."
            )
        )
