# CE'25 Routine — BUET Civil Engineering Routine Tracker

Installable web app (PWA) for BUET CE'25 Sections A, B, and C with:
- Regular routine, **This week / Next week** dynamic routine (Asia/Dhaka Sat–Wed weeks, Thu/Fri rollover), CT tracker with live 24-hour countdowns, notice board, lazy-loaded CR panel, offline IndexedDB cache, FCM web push, and a versioned REST API (`/api/v1/`, OpenAPI docs at `/api/docs/`).
- Production runs **Python only** (Django 5.2 LTS + DRF + WhiteNoise). Node.js is only needed on your own computer when changing the Vue 3 frontend.

---

## 1. Running Locally

### First time setup
```bash
cd "/mnt/internal/Programming/Civil Routine"

# 1. Virtual environment & Python dependencies (already installed locally)
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# 2. Environment variables
cp .env.example .env
# Edit .env: generate a real DJANGO_SECRET_KEY:
# ./venv/bin/python -c "import secrets; print(secrets.token_urlsafe(50))"
# For local HTTP testing, set DJANGO_DEBUG=True and DJANGO_SECURE_SSL_REDIRECT=False.

# 3. Database migrations & initial Sections A/B/C (no fake courses or slots)
./venv/bin/python manage.py migrate
./venv/bin/python manage.py seed_sections

# 4. Create the 6 CR accounts (saves random temp passwords printed ONCE)
./venv/bin/python manage.py create_cr_accounts

# 5. Create your superuser account
./venv/bin/python manage.py createsuperuser

# 6. Collect Django Admin/OpenAPI static files
./venv/bin/python manage.py collectstatic --noinput
```

### Rebuilding the frontend (only if you edit files inside `frontend/`)
```bash
cd frontend
npm install
npm run build        # outputs directly to ../backend/frontend_dist/
```
*(No Node.js server runs in production — upload `backend/frontend_dist/` directly.)*

### Start the local server
```bash
cd "/mnt/internal/Programming/Civil Routine"
./venv/bin/python manage.py runserver 127.0.0.1:8000
```
- Student site: `http://127.0.0.1:8000/`
- CR panel: `http://127.0.0.1:8000/cr`
- API docs (OpenAPI): `http://127.0.0.1:8000/api/docs/`
- Django admin: `http://127.0.0.1:8000/admin/`

### Running automated tests
```bash
./venv/bin/python manage.py test
cd frontend && npm test
```

---

## 2. Creating the Firebase Project (Web Push Notifications)

1. Go to the [Firebase Console](https://console.firebase.google.com/) and create a project (e.g. `ce25-routine`).
2. **Web App Config:** Project Settings → General → Add app → Web (`</>`). Copy `apiKey`, `authDomain`, `projectId`, `storageBucket`, `messagingSenderId`, and `appId`.
3. **VAPID Key:** Project Settings → Cloud Messaging → Web Push certificates → **Generate key pair**. Copy the public key.
4. **Service Account JSON:** Project Settings → Service accounts → **Generate new private key**. Save this JSON file **outside** the repository, `static/`, `media/`, and `frontend_dist/` folders (for example `/home/you/secrets/firebase-service-account.json` with `chmod 600`).
5. Put these values in `.env`:
   ```env
   FIREBASE_CREDENTIALS_PATH=/home/you/secrets/firebase-service-account.json
   FIREBASE_PROJECT_ID=your-project-id
   FIREBASE_API_KEY=...
   FIREBASE_AUTH_DOMAIN=...
   FIREBASE_STORAGE_BUCKET=...
   FIREBASE_MESSAGING_SENDER_ID=...
   FIREBASE_APP_ID=...
   FIREBASE_VAPID_KEY=...
   ```
   *(Because Django serves the web config at runtime via `/sw-config.js` and `/api/v1/meta/`, you do **not** need to rebuild the frontend with Node when adding or rotating Firebase keys!)*
6. Test outbound connectivity from the server:
   ```bash
   ./venv/bin/python manage.py check_push
   ```

---

## 3. Deploying on Free PythonAnywhere

1. **Upload the project** (ZIP or Git) to `/home/<USERNAME>/civil-routine/`. Include `backend/frontend_dist/` (already built locally). Do **not** upload `venv/`, `frontend/node_modules/`, or `.env`.
2. **Create a virtualenv & install Python packages** in a PythonAnywhere Bash console:
   ```bash
   cd ~/civil-routine
   python3.12 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
3. **Create `.env`** on PythonAnywhere:
   ```env
   DJANGO_SECRET_KEY=<long random string>
   DJANGO_DEBUG=False
   DJANGO_ALLOWED_HOSTS=<USERNAME>.pythonanywhere.com
   CSRF_TRUSTED_ORIGINS=https://<USERNAME>.pythonanywhere.com
   DJANGO_SECURE_SSL_REDIRECT=True
   TIME_ZONE=Asia/Dhaka
   ```
   Add the `FIREBASE_*` variables only after saving the service account file outside the project (e.g. `/home/<USERNAME>/secrets/firebase.json`).
4. **Initialize database & accounts**:
   ```bash
   python manage.py migrate
   python manage.py seed_sections
   python manage.py create_cr_accounts
   python manage.py createsuperuser
   python manage.py collectstatic --noinput
   ```
5. **Configure the Web app** (PythonAnywhere Dashboard → Web → Manual configuration → Python 3.12):
   - Virtualenv: `/home/<USERNAME>/civil-routine/venv`
   - WSGI configuration file: copy from [`deploy/pythonanywhere_wsgi.py.example`](deploy/pythonanywhere_wsgi.py.example) and replace `<USERNAME>`.
   - Static files mapping: URL `/static/` → Directory `/home/<USERNAME>/civil-routine/backend/staticfiles`
   - *(Media attachments are served securely through Django `/api/v1/notices/<id>/attachment/` with `nosniff`, so no public `/media/` mapping is required.)*
   - Enable **Force HTTPS** under Web → Security.
6. **Reload** the web app from the Web tab.
7. **Check push allowlist:** Run `python manage.py check_push`. Note that **free PythonAnywhere** routes outbound HTTP/HTTPS through a proxy allowlist (`http://proxy.server:3128`). If Google's `fcm.googleapis.com`, `oauth2.googleapis.com`, or `iid.googleapis.com` are blocked on the free tier, the website, routine, CTs, notices, and offline PWA all continue working — push will work once upgraded or moved to the Azure Ubuntu VM.
8. **Important Free-Tier Reminder:** PythonAnywhere requires you to click **Run until 3 months / 1 month from today** from the Web tab periodically (free web apps expire if not renewed). No scheduled tasks, cron jobs, or always-running workers are used by this app.

---

## 4. Moving Later to an Azure for Students Ubuntu VM

Because the app is completely portable, moving hosts means copying **3 things**: `db.sqlite3`, `backend/media/`, and `.env` (plus the Firebase service account file if used).

1. **Create VM:** Choose Ubuntu 24.04 LTS, a free-eligible VM size (e.g. `Standard_B1s` or `B2pts_v2` / `B2ats_v2` depending on current Student offer), and a **30–64 GB** OS disk (<= 64 GB to stay within free disk quota). Open ports `22`, `80`, and `443`.
2. **Install system packages:**
   ```bash
   sudo apt update && sudo apt install -y python3-venv nginx certbot python3-certbot-nginx
   ```
3. **Copy app + data** into `/srv/ce25-routine` and create the venv:
   ```bash
   cd /srv/ce25-routine
   python3 -m venv venv
   ./venv/bin/pip install -r requirements.txt gunicorn
   # Optional for PostgreSQL: ./venv/bin/pip install -r requirements-postgres.txt
   ./venv/bin/python manage.py migrate
   ./venv/bin/python manage.py collectstatic --noinput
   ```
4. **Update `.env`:** Set `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` to your domain, keep `DJANGO_DEBUG=False`. To switch to PostgreSQL later, set `DATABASE_URL=postgres://user:pass@127.0.0.1:5432/civil_routine`.
5. **Gunicorn + systemd:** Copy [`deploy/azure_gunicorn.service.example`](deploy/azure_gunicorn.service.example) to `/etc/systemd/system/ce25-routine.service`, then:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now ce25-routine.service
   ```
6. **Nginx + HTTPS (Let's Encrypt):** Copy [`deploy/azure_nginx.conf.example`](deploy/azure_nginx.conf.example) to `/etc/nginx/sites-available/ce25-routine`, replace `routine.example.com`, enable it, and run:
   ```bash
   sudo ln -s /etc/nginx/sites-available/ce25-routine /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   sudo certbot --nginx -d routine.example.com
   ```
7. **Verify push:** Run `/srv/ce25-routine/venv/bin/python manage.py check_push`.

---

## 5. Backup & Restore

- **One-click backup (Superuser):** Log in at `/cr` → **Admin** tab → **Download backup**. This downloads a ZIP containing a consistent SQLite snapshot (`db.sqlite3`), `media/` attachments, and `backup_info.txt`.
- **Daily automated VM backup:** Copy [`deploy/backup.sh.example`](deploy/backup.sh.example) to `/srv/ce25-routine/deploy/backup.sh`, `chmod +x`, and add to crontab (`crontab -e`):
  ```cron
  0 3 * * * /srv/ce25-routine/deploy/backup.sh
  ```
- **Restore:** Stop the server, replace `db.sqlite3` and `backend/media/` from your backup archive (keep `.env` and your Firebase key file safe), run `python manage.py migrate`, and start the server again.

---

## 6. One-Page Guide for CRs (Simple English)

1. **Log in:** Open `/cr` on your phone or laptop and sign in with your CR username (`cr_a1` … `cr_c2`). On your first login, you must set your own private password.
2. **Check your section:** The panel opens on your own section. You *can* edit another section if needed — watch for the yellow banner: **"You are editing Section B"**.
3. **Add courses & teachers first (or right inside the grid):** Go to **Courses & Teachers** to add course codes (like `CE 101`), titles, types (`Theory` or `Sessional`), and teachers, then assign teachers per section. If you ever fix a course code or title later, it updates everywhere on the site automatically.
4. **Build the regular routine:** Go to **Routine**. Tap any empty cell to add a class. Sessionals default to 3 periods; theory defaults to 1. Both span and start/end times can be edited. Use **Copy** to duplicate a block to another day, period, or section. Overlap for the same students is blocked; shared rooms across sections show a warning but are allowed.
5. **Make weekly changes (never breaks the regular routine):** Go to **Changes**, pick a date, and choose **Cancel**, **Reschedule**, **Add Class**, or **Cancel Whole Day**. Changes only affect that date.
6. **Schedule CTs:** Go to **CTs**. Select 1, 2, or all 3 sections in **one** CT record so editing it updates every selected section. Duration can stay blank (default 30 min is used for clash warnings and moving finished CTs to Past).
7. **Post notices & send alerts:** After saving a class change or CT, you are asked **"Post this to the notice board?"**. Clicking **Publish** does **not** send a push notification by itself — tap **Notify** when you are ready to alert subscribed students. Editing a notice never re-sends a push automatically.
8. **Find free slots:** Use **Free Slots** for makeup classes or common CTs. Always verify teacher and room availability separately.
9. **Made a mistake?** Open **Activity Log** and tap **Undo** to revert or restore deleted items. If two CRs edit the same item at once, you will see a conflict warning — tap **Load latest**, review, and save again.
10. **Changing CRs / term start date:** Ask the superuser (Admin tab) to deactivate old CR accounts, reset passwords, set the term start date, or download backups.
