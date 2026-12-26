from django.core.management.base import BaseCommand

from apps.academics.models import Section
from apps.accounts.models import User

CR_SPECS = [
    ("cr_a1", "A", 1),
    ("cr_a2", "A", 2),
    ("cr_b1", "B", 1),
    ("cr_b2", "B", 2),
    ("cr_c1", "C", 1),
    ("cr_c2", "C", 2),
]


class Command(BaseCommand):
    help = "Create the 6 CR accounts (cr_a1..cr_c2) with default passwords matching their usernames."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete all non-superuser CR accounts and recreate cr_a1..cr_c2 with default passwords.",
        )

    def handle(self, *args, **options):
        reset = options["reset"]
        if reset:
            deleted_count, _ = User.objects.filter(is_superuser=False).delete()
            self.stdout.write(f"Deleted {deleted_count} non-superuser row(s) (including cascaded login links).")

        created_rows = []
        for username, section_code, subsection in CR_SPECS:
            section, _ = Section.objects.get_or_create(
                code=section_code,
                defaults={"name": f"Section {section_code}", "order": {"A": 1, "B": 2, "C": 3}[section_code]},
            )
            user = User.objects.filter(username=username).first()
            if user is None:
                User.objects.create_user(
                    username=username,
                    password=username,
                    section=section,
                    subsection=subsection,
                    must_change_password=False,
                    is_active=True,
                )
                created_rows.append((username, section_code, subsection, "created"))
            else:
                self.stdout.write(f"Skipped existing account: {username} (use --reset to recreate defaults).")

        if created_rows:
            self.stdout.write("\nDefault CR accounts ready:")
            self.stdout.write("-" * 52)
            for username, sec, sub, action in created_rows:
                self.stdout.write(f"{username:<8} | Section {sec}{sub} | {action:<7} | password: {username}")
            self.stdout.write("-" * 52)
            self.stdout.write(
                self.style.SUCCESS(
                    "CRs can log in directly (with a one-time dismissible prompt to change password) "
                    "or use a superuser-generated temporary login link."
                )
            )
