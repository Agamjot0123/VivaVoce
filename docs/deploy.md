# Hosting VivaVoce on the web

There are two ways to host it. Both serve the same app.

| | **A. Free: Vercel + Render + Neon** (recommended) | **B. Your own server** |
|---|---|---|
| Cost | ₹0 (free tiers) | A small VPS (~₹400–600/month) |
| Web app | Vercel | Docker on the server, behind Caddy (automatic HTTPS) |
| API | Render free web service (Docker) | Docker on the server |
| Database | Neon free Postgres | Postgres in Docker |
| Catch | The API sleeps after 15 idle minutes, so the first visit after that waits about a minute | You run the server |

## Why the API isn't on Vercel too

Vercel is ideal for the Next.js web app. The API, though, does more than call AI services:
- It reads GitHub repositories and the report PDF.
- It converts recorded answers with **ffmpeg**, so Sarvam can take answers longer than 30 s.
- It renders the report PDF with **WeasyPrint**, which needs system libraries.
- It runs viva preparation and scoring as **background jobs** that take 10–60 s and stream progress.

Vercel's Python functions have neither ffmpeg nor those libraries, and they don't keep work running after
a response. Render runs the API's existing Docker image unchanged, and the API idles at about 100 MB of
memory, which fits the free 512 MB.

Uploaded files (report PDFs and recorded answers) are stored **in the database** (D76), so nothing is lost
when Render's temporary disk is wiped.

---

## A. Free: Vercel (web) + Render (API) + Neon (database)

```
browser ──HTTPS──▶ Vercel: Next.js ──/api/* rewrite──▶ Render: FastAPI (Docker) ──▶ Neon: Postgres
```

The browser only ever talks to the Vercel domain. Vercel forwards `/api/*` to Render, so the login
cookie is first-party and no CORS setup is needed.

### 1. Database: Neon

1. Sign up at [neon.com](https://neon.com) and create a project. Pick region **AWS Asia Pacific
   (Singapore)**, which is the same region as the Render service below.
2. Under **Connect**, turn **Connection pooling off** and copy the connection string. It looks like
   `postgresql://user:pass@ep-xxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`.
   - The pooled URL (with `-pooler` in the host) doesn't work with the API's driver.
   - Paste the URL as-is. The API converts it to the driver it uses.

### 2. API: Render

1. Push the repository to GitHub (already done for this repo).
2. At [render.com](https://render.com), choose **New → Blueprint** and pick the repository. Render reads
   [`render.yaml`](../render.yaml) and asks for the secret values:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | The Neon string from step 1 |
   | `GROQ_API_KEY` | Question planning, answer checking and Whisper speech-to-text (Groq is the primary provider) |
   | `GEMINI_API_KEY` | Optional second provider |
   | `GITHUB_TOKEN` | A fine-grained token with public read access. It raises GitHub's limit from 60 to 5,000 requests an hour. |

   Render generates `JWT_SECRET` itself. The blueprint is set up for a **public demo**:
   - `DEMO_MODE=true`, with demo data reset every 24 hours (`DEMO_RESET_HOURS`). The reset waits while a
     viva is in progress.
   - `SPEECH_PROVIDER=mock`: the browser's own voice and speech recognition, free, and best in
     Chrome/Edge.
   - `LLM_DAILY_TOKEN_BUDGET=200000`. Past it, vivas use the offline mock for the rest of the day.

   For the Sarvam voice, set `SPEECH_PROVIDER=sarvam` and add `SARVAM_API_KEY` under **Environment**,
   and set a spending limit in Sarvam's console. For a real class, see section C.
3. Wait for the first deploy, which takes about 5–8 minutes. Opening
   `https://vivavoce-api.onrender.com/healthz` should show `"status":"ok"`. Your service name may
   differ, so copy the URL from the dashboard.

On every start, including each wake-up from sleep, the API migrates the database and resets the demo
data. Visitors' vivas and uploads are deleted, and the sample vivas come back.

### 3. Web: Vercel

1. At [vercel.com](https://vercel.com), choose **Add New → Project** and import the repository.
2. Set **Root Directory** to `apps/web`. The framework (Next.js) is detected automatically.
3. Add one **Environment Variable**, `API_PROXY_TARGET`, set to your Render URL, e.g.
   `https://vivavoce-api.onrender.com` (no trailing slash). It's read at build time.
   - Demo mode is on by default. For a real class, also set `NEXT_PUBLIC_DEMO_MODE=false` (section C).

4. Click **Deploy**, then open the `*.vercel.app` URL. You can add your own domain under
   **Settings → Domains**.

If you change a variable later, redeploy (**Deployments → ⋯ → Redeploy**).

### 4. Keeping the API awake (optional)

Render's free service sleeps after 15 minutes without requests, and the next visitor waits about a
minute. To avoid that, have a free monitor request the health URL every 10 minutes:
[UptimeRobot](https://uptimerobot.com) or [cron-job.org](https://cron-job.org) →
`https://<your-api>.onrender.com/healthz`.

Render's 750 free hours a month are enough for one service running all month. The daily demo reset still
runs when the API never sleeps.

### Free-tier limits to know

- **Render free:**
  - 512 MB RAM and a slow CPU, so planning a viva takes a little longer.
  - Bandwidth is limited (5 GB a month at the time of writing). Each viva moves roughly 2–5 MB of audio.
  - A restart in the middle of a job marks that job as failed, and the student sees **Try again** (D76).
- **Neon free:**
  - Storage is limited (0.5–1 GB per project, depending on the current plan).
  - A finished viva takes roughly 1–5 MB, mostly recorded audio and the report PDF. That's a few
    hundred vivas.
- **Vercel Hobby** is for non-commercial use. A college project or demo is fine.
- **Vercel's proxy:**
  - Requests forwarded to Render time out after 120 s. The longest request is a cold start, at about
    60 s.
  - Progress streams reconnect and replay on their own, so long jobs are unaffected.
  - If a large report upload fails with *413*, Vercel's request size limit applies to the proxy. Export
    the PDF smaller (under about 4.5 MB) or use option B.

---

## B. Your own server (Docker + Caddy)

CI builds and smoke-tests this exact setup on every push, using `DOMAIN=localhost`.

```
browser ──HTTPS──▶ Caddy :443 ──▶ web :3000 ──/api/*──▶ API :8000 ──▶ Postgres, Redis ◀── worker
```

1. Get a Linux VPS with 2 GB RAM. The Next.js build needs it; at runtime the stack uses under 1 GB.
   - Install Docker with `curl -fsSL https://get.docker.com | sh`.
   - Point a DNS **A record** for your domain at the server.
   - Open ports 80 and 443.
2. Configure and start:

   ```bash
   git clone https://github.com/Agamjot0123/VivaVoce.git && cd VivaVoce
   cp .env.example .env
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # → JWT_SECRET
   nano .env      # DOMAIN, JWT_SECRET, DEMO_MODE, ADMIN_EMAIL/ADMIN_PASSWORD, API keys
   make prod-up   # = docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d --wait
   ```

   Open `https://<DOMAIN>`. Caddy gets the certificate on the first request.
   - The overlay forces `ENV=prod` and publishes only ports 80 and 443.
   - Compose refuses to start without `DOMAIN` and `JWT_SECRET`.
3. Day to day:

   | Task | Command |
   |---|---|
   | Logs | `make prod-logs` |
   | Update | `git pull && make prod-up` (migrations run on start) |
   | Back up | `docker compose exec -T db pg_dump -U vivavoce vivavoce \| gzip > vivavoce-$(date +%F).sql.gz`. Files are in the database, so this is everything. |
   | Restore | `gunzip -c vivavoce-DATE.sql.gz \| docker compose exec -T db psql -U vivavoce vivavoce` |

   Never run `down -v` on the server. It deletes the database and certificate volumes.

---

## C. Demo or real class, and accounts

**`DEMO_MODE=true`: public demo.**
- The sign-in page has one-click Student and Instructor buttons, and the Examiner's notes and presenter
  bar are available.
- Everyone who clicks the same button shares that account, so visitors see each other's vivas and can
  reset the demo data.
- Demo accounts can't add people or change passwords.
- The sign-in and New viva pages say so: "Public demo… don't upload anything private".
- Demo data resets on every API start and every `DEMO_RESET_HOURS` (default 24, `0` = off). The reset
  also deletes visitors' uploads and recordings, so the free database doesn't fill up.
- `ADMIN_EMAIL` isn't needed. Leave it empty.

**`DEMO_MODE=false`: real class.**
- The one-click logins are hidden, and the API refuses them.
- The demo accounts can't sign in with their published password, and no demo data is seeded.
- On option A, set it in both places: `DEMO_MODE` on Render and `NEXT_PUBLIC_DEMO_MODE` on Vercel. Then
  redeploy the web app.

**Accounts:**
- **The admin.** `ADMIN_EMAIL` / `ADMIN_PASSWORD` creates an instructor on startup if that email isn't
  registered yet. Later password changes made in the app are kept, and the variable is never applied
  again.
  - Use a long password on a public site. The lockout (10 wrong tries per 15 minutes) slows guessing
    but doesn't stop a short, common password.
- **People page.** Instructors add students and instructors here.
  - **Generate** makes a 12-character first password to hand over privately.
  - Saving an existing student's email again sets a new password, which is how you reset a forgotten one.
  - An instructor can't change another instructor's account.
- **Change password.** Everyone uses the key icon in the header to change their own password.
- **Forgotten instructor password.** Run the script with the server's `DATABASE_URL` from any machine
  with the repo:

  ```bash
  cd apps/api && DATABASE_URL='<the Neon/Postgres URL>' .venv/bin/python -m scripts.create_user you@uni.edu "Your Name" instructor
  ```

> One deployment is one class: every instructor sees every completed viva in the cohort view.
> There is no self-service sign-up, emailed password reset or SSO.

## D. Costs and safety limits

- **AI spend.** It is capped by `LLM_DAILY_TOKEN_BUDGET` across all users, and the budget resets daily.
  - In demo mode, going over the budget falls back to the offline mock.
  - Otherwise, going over returns "Daily AI budget reached".
- **Speech (Sarvam/Groq) has no budget.** Each answer is one speech-to-text call of up to 90 s, and each
  question is one voice clip. Set a spending limit in the provider consoles, or use
  `SPEECH_PROVIDER=mock` (the browser's own voice) for a public demo.
- **Login and sessions:**
  - After 10 wrong passwords for an email in 15 minutes, that email is locked for 15 minutes.
  - Sessions last 12 hours, in an HttpOnly, Secure, SameSite=Lax cookie.
  - The API refuses to start on a hosted server (`ENV=demo|prod`) with a missing or weak `JWT_SECRET`.
- **Uploads.** Uploads are limited to 15 MB for reports and 3 MB for answer audio.
- **Security headers.** `nosniff`, `X-Frame-Options: DENY`, a referrer policy, and a permissions policy
  that allows only the microphone.
