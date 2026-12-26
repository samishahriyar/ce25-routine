# BUET CE’25 Routine Tracker: Antigravity build prompt

Prepared 26 December 2026. Paste this whole document into Antigravity.

## 1. Your role and how to work

You are a senior full-stack engineer and UI/UX designer. Build a production-ready class routine tracker for BUET Civil Engineering, Batch 25, Sections A, B and C.

- First read this whole brief and write an implementation plan with the data model, API list, folder structure and milestones. Then build milestone by milestone.
- Run and test each milestone before starting the next one.
- If something here is ambiguous or technically unwise, tell me and propose a fix. Do not silently change a requirement.
- Never invent course titles, teacher names, rooms or times. Leave unknown values blank and editable.
- CRs enter the whole routine by hand in the CR panel, so routine viewing and editing must be built first.

## 2. Product summary

An installable website (PWA) used by about 200 students on phones and laptops. It has:

1. Regular routine (static, the predefined weekly routine)
2. This week and next week (dynamic routine, with cancellations and added classes)
3. CT tracker with countdowns
4. Notice board
5. CR panel for editing everything
6. Web push notifications through Firebase Cloud Messaging (FCM)
7. A versioned REST API that a future Android app can use

Do NOT build an Android app or APK now. Only keep the API ready for it.

## 3. Technology

- Backend: Python, Django 5.2 LTS (latest patch), Django REST Framework.
- Frontend: Vue 3, Vite, Vue Router, as a single-page app with no full reload between pages. Use vite-plugin-pwa with a custom service worker (injectManifest).
- Build the frontend locally and serve the built files through Django with WhiteNoise. The production server must need only Python, not Node.
- Database: SQLite, configured so that PostgreSQL can be used later by changing an environment variable.
- Push: the firebase-admin Python package on the server and the Firebase web SDK in the browser.
- No Redis, Celery, WebSockets, cron jobs or always-running processes. The app must work on a free PythonAnywhere account.
- All secrets and environment settings come from environment variables or a .env file that is never committed. Provide .env.example.
- Time zone: Asia/Dhaka for all dates and times. Do not rely on the visitor’s device time zone.

## 4. Users and permissions

| Role | Count | Can do |
| --- | --- | --- |
| Student | about 200 | View everything, choose section and subsection, enable notifications. No login. |
| CR | 6 | Edit all content of all three sections. |
| Superuser (me) | 1 | Everything a CR can do, plus manage CR accounts, restore data, download backups and use Django admin. |

- The six CR accounts are cr\_a1, cr\_a2, cr\_b1, cr\_b2, cr\_c1 and cr\_c2, one from each subsection.
- The subsection is only account information. The two CRs of a section act as equal section CRs, because CTs and most changes are section-wide.
- After login, the panel opens on the CR’s own section. Editing another section is allowed, but show a clear banner: “You are editing Section B”.
- Provide a management command that creates the six accounts with random temporary passwords, prints them once, and forces a password change at first login. Never hardcode a password.
- CRs can change their own password. The superuser can reset or deactivate any CR, which is needed when CRs change.

## 5. Data model

Design clean relational models along these lines. Every content record has created\_at, updated\_at, created\_by, updated\_by and a version number.

- **Section**: name (A, B, C), subsections (1 and 2).
- **Course**: code, title (optional), type (theory or sessional). This is the single source of truth. Every routine block, change, CT and teacher list refers to it by foreign key, so editing a code or title once updates the whole site.
- **Teacher**: full name, designation (optional).
- **CourseTeachers**: section, course, many teachers. A block shows all teachers of that course for that section. Do not show which teacher takes which class. Keep the schema easy to extend with a per-block teacher later.
- **RoutineSlot** (regular routine): section, weekday, start period, span, course (empty for a reserved block), label (free text for a reserved block), audience (whole section, subsection 1 or subsection 2), room, start time, end time.
- **RoutineChange** (dated): section, date, kind (cancel or add), the regular slot being cancelled (for cancel), course, start period, span, audience, room, start time, end time, note, linked change (to pair a reschedule).
- **CT**: course, sections (multi-select), date, start time, duration (optional), room (optional), syllabus, note, status (scheduled or cancelled).
- **Notice**: title, body, target sections (multi-select), pinned, optional attachment, last notified time, last notified by.
- **PushDevice**: FCM token, section, subsection, active, last seen. Store no personal data.
- **ActivityLog**: user, time, action, object, before and after values as JSON.

Use soft delete for notices, CTs, courses, teachers, slots and changes, so that any of them can be restored.

## 6. Time grid

- Days: Saturday, Sunday, Monday, Tuesday, Wednesday. Thursday and Friday are off.
- Nine columns: 8:00-8:50, 9:00-9:50, 10:00-10:50, 11:00-11:50, 12:00-12:50, 1:00-1:50, 2:00-2:50, 3:00-3:50, 4:00-4:50.
- A theory class normally takes one column.
- A sessional normally spans three columns. It is mainly in the 11-2 or 2-5 window, and sometimes 8-11. The block shows its start and end time, filled in from its columns (8:00-10:50, 11:00-1:50 or 2:00-4:50) and editable.
- The CR selects the start column and span. Default the span to 3 for a sessional and 1 for theory, fill in the times from the columns, and let the CR override both.
- When two subsections have classes at the same time, stack them inside the same cell, each labelled (A1, A2 and so on).
- Block two classes that would overlap for the same students (same audience, or whole section against a subsection). Warn, but allow, when a room is used by two sections at once.

## 7. Screens

### 7.1 First visit and Settings

- On the first visit, ask for section (A, B, C) and subsection (1, 2 or both). Save the choice in localStorage and never ask again.
- Settings changes section and subsection, theme (system, light, dark) and notifications, shows the last data update time, and has a “Check for updates” button.
- Students see their own section by default. A quick switcher lets them look at another section without changing the saved choice.
- A selected subsection hides the other subsection’s sessionals.

### 7.2 This week and next week (the home page)

- Two tabs, “This week” and “Next week”, each with real dates.
- Each week is exactly the regular routine unless a CR has made a change for a specific date. Changes apply to that date only and never alter the regular routine.
- A week runs Saturday to Wednesday. On Thursday and Friday, “This week” means the coming Saturday’s week. The superuser sets the term start date. Before it, show the first week of the term.
- Also mark scheduled CTs on their date and time.

Block states, each shown with colour AND a text label or icon:

| State | Appearance |
| --- | --- |
| Upcoming, unchanged | Plain surface (white in light mode, dark card in dark mode) |
| Happening now | Accent outline, label “Now” |
| Next class | Label “Next” |
| Finished | Grey and faded |
| Added | Green, label “Added” |
| Cancelled | Red, course code struck through, label “Cancelled”, stays visible |

Now, Next and Finished update on screen without a reload. An added or cancelled block that is over is faded but keeps its label.

### 7.3 Regular routine

The unchanged weekly grid, with no change colours. Include the course teacher table below it and a clean print style for A4 landscape.

### 7.4 Course details

- A block shows only the course code (plus subsection and state label) so the grid stays clean.
- On devices with a mouse, hover or keyboard focus opens a popover.
- On touch devices, tap opens a bottom sheet.
- Details: course code, course title, course teachers for that section, room, start and end time, and any change note. If a title or teacher is blank, show “Not added yet”.
- Detect the input type with the hover and pointer media queries, not the screen width.

### 7.5 CT tracker

- Cards for upcoming CTs sorted by date: course code, sections, date, day, time, room, syllabus.
- Starting exactly 24 hours before a CT, its card shows a live countdown (hours, minutes, seconds). Calculate it in the browser.
- Default filter is the student’s section, with an option to show all.
- Cancelled CTs stay visible and clearly marked until their original date passes. Finished CTs move to a “Past” tab.
- A CT can belong to one, two or all three sections. It is one record, so one edit updates every selected section.

### 7.6 Notice board

Pinned notices first, then newest first. Show title, date, target sections, body and attachment. Attachments are PDF or image, at most 5 MB, checked on the server. Mark unread notices using local storage. Deep links such as /notices/12 must work.

## 8. CR panel

Login at /cr. It is part of the same app, but its code loads only when needed. It must be easy to use on a phone.

- **Regular routine**: edit on a visual grid. Tap an empty cell to add, tap a block to edit or delete.
- **Weekly changes**: pick a date or week, then cancel a class, add a class, or reschedule (which creates a linked cancel and add). Allow “Cancel the whole day” with a reason, for holidays. Any change can be undone.
- **CTs**: add, edit, reschedule, cancel, delete. Multi-select sections. Warn if the time clashes with a class of any selected section.
- **Notices**: add, edit, pin, remove, attach a file, notify.
- **Courses and teachers**: full editing, including which teachers belong to each course in each section.
- **Free slot finder**: calculate live from the regular routine plus dated changes. For a chosen date, sections and time window, show the periods free for all selected sections (common CT), for a whole section (makeup class) or for a subsection (three-column makeup sessional). Label results: “Probable. Teacher and room availability not checked.”
- **Activity log**: who changed what and when, with one-tap undo or restore.
- **Edit conflicts**: if two CRs edit the same record, reject the older save (HTTP 409), show the new values and let the CR retry.
- Ask for confirmation before any delete.

## 9. Notice and notification flow

1. After a CR adds, edits, reschedules or cancels a CT, or cancels, adds or reschedules a class, ask: “Post this to the notice board?” with Yes and No.
2. If Yes, open a pre-filled notice with the course, old and new date and time, and the correct target sections. The CR can edit it before publishing.
3. Publishing does NOT send a push by itself. Each notice has a “Notify” button, also offered right after publishing.
4. Notify shows a confirmation with the target sections. Prevent double sends, and show when and by whom it was last sent. Editing a notice never re-sends it automatically.
5. The push opens that notice when tapped.

## 10. Push notifications (FCM web push)

The server contacts FCM only when a CR presses Notify. Student devices must never poll on a timer.

- Ask for permission only after the student taps “Enable notifications”, never on page load.
- Get the FCM token with the VAPID key and send it with the chosen section to the server.
- The server subscribes tokens to topics (sec-a, sec-b, sec-c) with the Admin SDK. For several sections, send one message with a topic condition so that nobody gets duplicates.
- When the student changes section or disables notifications, move or remove the subscription. Deactivate invalid tokens.
- Use ONE service worker for both PWA caching and Firebase messaging, and pass its registration to getToken. Handle foreground and background messages without showing duplicates.
- On a push, also refresh cached data.
- iPhone and iPad support web push only after the site is added to the Home Screen (iOS 16.4 or later). Detect this and show short install instructions.
- Sending runs inside the request, with a timeout and a clear success or failure message. A failed push must never lose the notice.
- Add a command `python manage.py check_push` that tests the connection to Google from the server. On free PythonAnywhere, outbound traffic goes through a proxy with an allowlist, so make the Firebase calls respect the proxy and tell me clearly if they are blocked.

## 11. Caching, updates and offline use

The goal is that opening the site downloads almost nothing when nothing has changed.

- Precache the app shell (HTML, CSS, JavaScript, icons, fonts) in the service worker. Page switches never reload.
- Use content-hashed file names with long cache headers. index.html and the service worker must revalidate so new releases are picked up.
- Store API data on the device (IndexedDB).
- /api/v1/meta/ returns a small response with a data version and last-updated time for each resource, taken from the server, not the phone clock.
- Check it when the app opens, when it returns to the foreground, when a push arrives and when the user taps “Check for updates”. Download only the resources whose version changed. No interval polling.
- Support ETag or If-None-Match as well.
- Offline, show the saved routine, CTs and notices with “Offline. Last updated ...”.
- When a new version of the site is deployed, show “New version available” with a Reload button.

## 12. API

All routes are under /api/v1/. Public reads need no login. Writes need a logged-in CR (Django session with CSRF protection). Design it so that token authentication can be added later for an Android app without breaking anything.

| Purpose | Route |
| --- | --- |
| Versions and last update | GET meta/ |
| Sections, courses, teachers | GET sections/, courses/, teachers/ |
| Regular routine | GET routine/regular/?section=A |
| Merged dated week | GET routine/week/?section=A&start=YYYY-MM-DD |
| CTs | GET cts/?section=A |
| Notices | GET notices/?section=A, GET notices/{id}/ |
| Push registration | POST and DELETE push/devices/ |
| CR login, logout, password | auth/... |
| CR writes | POST, PATCH, DELETE on each resource |
| Send push | POST notices/{id}/notify/ |

- The server does the merging of regular routine and changes, so that the website and a future app behave the same.
- Use pagination for notices and past CTs, consistent JSON errors, and ISO 8601 dates.
- Generate OpenAPI documentation at /api/docs/.

## 13. Design

Aim for a calm, fast, precise interface inspired by engineering drawing sheets. Readability comes before decoration.

- Header styled like a drawing title block: batch, section, week dates.
- Thin grid lines, small corner radius, very little shadow, no decorative gradients.
- Fonts, self-hosted: IBM Plex Sans for text, IBM Plex Sans Condensed for the grid.
- Define colours as CSS variables:

| Token | Light | Dark |
| --- | --- | --- |
| Background | #F4F6F8 | #10161D |
| Surface | #FFFFFF | #18212B |
| Text | #16202A | #E6EDF3 |
| Accent (blueprint blue) | #1F5FAD | #6FA8FF |
| Added | #1B7F4B | #4CC78A |
| Cancelled | #C0362C | #FF7B72 |
| Finished | #7A8694 | #7D8894 |

- Light and dark mode follow the device by default, with a manual switch and no flash of the wrong theme.
- Phones: bottom navigation (Routine, CTs, Notices, Settings). Routine has This week, Next week and Regular.
- Phone routine: default to a day view for today (or the next class day) as a vertical timeline, with day tabs and swipe. A toggle shows the full week grid, which scrolls sideways with a sticky day column and time header and jumps to the current time. It must work well in landscape.
- Tablets and laptops: full week grid with days as rows and the nine periods as columns. Navigation at the top or side.
- The page body must never scroll sideways. Only the grid does.
- Support widths from 320 px to large screens, touch targets of at least 44 px, keyboard use, screen readers, sufficient contrast and reduced motion.
- Include loading, empty and error states with plain, helpful wording.
- App name: “CE’25 Routine”. Make a simple original icon. Do not use the BUET logo unless I supply the file.

## 14. Security

- DEBUG off in production, HTTPS only, secure cookies, correct ALLOWED\_HOSTS and CSRF settings.
- Limit repeated failed logins.
- Check permissions on the server for every write. Never rely on hidden buttons.
- Treat notice text as plain text or sanitised Markdown so no script can be injected.
- Validate attachment type and size and store files under random names.
- Rate-limit push device registration.
- Keep the Firebase service account file outside the repository and static folders.

## 15. Initial data

Start with an empty routine. At setup, create only Sections A, B and C, each with subsections 1 and 2. Do not pre-fill any course, teacher, room, routine block, CT or notice. Use made-up placeholder data only inside automated tests.

CRs enter everything by hand, so make entry fast on phones and laptops:

- Add a course or teacher from inside the block editor without leaving the grid.
- Copy a block to another day, column or section.
- When a section has no routine yet, show “The routine has not been added yet”.

## 16. Deployment and documentation

Write a beginner-friendly README with exact commands for:

1. Running locally.
2. Creating the Firebase project, web app config, VAPID key and service account key.
3. Deploying to a free PythonAnywhere account first: virtual environment, WSGI, static and media files, environment variables, migrations, initial sections and CR accounts. Note that a free web app must be renewed monthly from the dashboard, and do not depend on scheduled tasks.
4. Moving to an Azure for Students Ubuntu VM later: Nginx, Gunicorn, systemd, HTTPS with Let’s Encrypt, a 64 GB or smaller disk and a free-eligible VM size.
5. Backup and restore, including a superuser-only “Download backup” button (database plus attachments) and a daily backup script for the VM.
6. A one-page guide for CRs in simple English.

Keep data portable, so that moving hosts means copying the database, the media folder and the environment file.

## 17. Milestones and tests

1. Models, public API, CR login, regular routine viewing and editing (with courses and teachers), section choice, responsive design, deployed. This is urgent.
2. Weekly changes and the dated week view, with activity log and undo.
3. CT tracker, notice board, notice prompts and free slot finder.
4. PWA caching, offline mode, update checks.
5. FCM web push.
6. Hardening, accessibility, documentation.

Write automated tests for at least: week merging and date boundaries (Thursday, Friday, before the term start date), clash rules, permissions, edit conflicts, CT countdown start time, and notification targeting without duplicates.

The project is finished only when:

- A student can pick a section once and see the correct routine on a 360 px phone and on a laptop, in both themes.
- A CR cancels a class and it turns red for that date only, while the regular routine is unchanged.
- Renaming a course once updates every place it appears.
- A CT posted for two sections appears for both and not the third.
- With no data change, reopening the app requests only the small meta response from the data API.
- The saved routine opens with no internet.
- A notification reaches a subscribed phone with the site closed, only for the targeted sections.

Start by giving me your implementation plan.
