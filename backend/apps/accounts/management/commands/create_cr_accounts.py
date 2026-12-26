import secrets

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
    help = "Create the 6 CR accounts (cr_a1..cr_c2) with random temporary passwords printed once."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Reset passwords and re-enable forced password change for existing CR accounts.",
        )

    def handle(self, *args, **options):
        reset = options["reset"]
        printed = []

        for username, section_code, subsection in CR_SPECS:
            section, _ = Section.objects.get_or_create(
                code=section_code,
                defaults={"name": f"Section {section_code}", "order": {"A": 1, "B": 2, "C": 3}[section_code]},
            )
            user = User.objects.filter(username=username).first()
            if user is None:
                temp_password = secrets.token_urlsafe(12)
                User.objects.create_user(
                    username=username,
                    password=temp_password,
                    section=section,
                    subsection=subsection,
                    must_change_password=False,
                    is_active=True,
                )
                printed.append((username, section_code, subsection, temp_password, "created"))
            elif reset:
                temp_password = secrets.token_urlsafe(12)
                user.set_password(temp_password)
                user.section = section
                user.subsection = subsection
                user.must_change_password = False
                user.is_active = True
                user.save()
                printed.append((username, section_code, subsection, temp_password, "reset"))
            else:
                self.stdout.write(f"Skipped existing account: {username} (use --reset to rotate password).")

        if printed:
            self.stdout.write("\nTemporary CR credentials (SAVE NOW — shown only once):")
            self.stdout.write("-" * 68)
            for username, sec, sub, pw, action in printed:
                self.stdout.write(f"{username:<8} | Section {sec}{sub} | {action:<7} | password: {pw}")
            self.stdout.write("-" * 68)
            self.stdout.write(
                self.style.SUCCESS("CRs can log in directly and change their password anytime inside the CR panel.")
            )
