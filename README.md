# Darb (درب)

**Darb shows a Codeforces student what to practise next, and shows their coach what to teach next.**

Live: **<https://teamrady.xyz>** · Team **LOGICORE** · BATU ICPC Judge Hackathon 2026

![Student dashboard](docs/screenshots/dashboard.png)

---

## The problem

A beginner on Codeforces has thousands of problems and no idea which ones matter for them.
They solve what they already like, so their weak topics stay weak.

A coach with 20–30 students has the opposite problem: they cannot read every student's
submissions, so the next training session is planned from a guess.

## What Darb does

**For students**

1. Sign in with GitHub or a one-time email code (no passwords).
2. Link a Codeforces handle and **prove it is yours**: Darb asks you to submit a Compilation Error
   on a random problem within a few minutes, then checks it through the Codeforces API.
3. Darb reads your submissions and finds your **3 weakest topics near your level**,
   with a reason for each ("failed 4 of 6 problems near your level", "core topic you haven't practised yet").
4. For each topic: **5 unsolved problems** a little above your rating, popular ones first.
5. **✨ Hint** on any suggested problem: 3 levels, from a nudge to an outline of the method.
   It never gives code or the final answer.

**For coaches**

1. Create a group, share an invite link, choose the rules: open or closed, approval needed or not, a member limit.
2. See every student in one table: rating, solved this week, weakest topic, last activity
   (least active first, so the student who needs you is on top).
3. **Suggestion for the next session**: the topic most students share among their weakest, with a rating range.
4. **✨ Lesson plan**: a 60-minute plan for that topic (warm-up, the idea, practice, common mistakes, homework),
   built only from problems in the right range, with no problem repeated.

Everything works in **Arabic and English**, on phones and laptops.

| Hint (3 levels) | Lesson plan | Coach view |
|---|---|---|
| ![Hint](docs/screenshots/hint.png) | ![Lesson plan](docs/screenshots/plan.png) | ![Group](docs/screenshots/group.png) |

| On a phone | In Arabic |
|---|---|
| ![Phone](docs/screenshots/mobile.png) | ![Arabic lesson plan](docs/screenshots/plan-ar.png) |

## How we tested it

Darb is tested in two ways:

- **108 automated tests** run on every change (the Codeforces and AI APIs are always mocked).
- **End-to-end with real Codeforces accounts**: our team used the live site as students and as a coach:
  signing up, proving a handle with a Compilation Error, joining a group by invite link,
  hints at all 3 levels, lesson plans, changing a handle, on phones and laptops, in Arabic and English.
  Small issues we found this way were fixed before release (for example, the buttons on small phones,
  and re-linking the same handle).

An open trial with students from our faculty is the next step (see the roadmap).

## How the analysis works

All analysis code is plain Python in [`analysis/`](analysis/) (no Django, no network), so it is unit-tested on saved Codeforces data.

- **Only problems near your level count**: rating within ±200 of yours. Problems far above or below say little.
- **Weakness score per tag** = 0.6 × fail rate (tried but never solved) + 0.4 × wrong attempts per problem (capped),
  plus a **core-topic penalty** when a topic every contestant must know (implementation, math, greedy,
  brute force, sortings…) is within your reach but you have solved fewer than 3 problems in it.
- **Recommendations**: has the weak tag, rated between your rating and +200, not solved yet,
  no Gym or unrated problems, most-solved first.
- **Group suggestion**: count how many students have each tag among their 3 weakest; the most shared tag wins,
  and the rating range follows the group's ratings.

## Under the hood

```
Browser ──► Cloudflare ──► nginx ──► gunicorn / Django 5.2 ──► PostgreSQL 16
                                          ▲
                        worker (sync_cf every 2 min) ──► Codeforces API
                        AI requests (server only)    ──► Abliterator API
```

- **Pages never call Codeforces.** A background worker syncs at most 5 handles per run and the problem set
  once a day, respecting the API limit (one request every 2 seconds). Pages only read our tables.
  A new student sees a live "analysing" page that updates itself until their data is ready.
- **Django 5.2 LTS**, django-allauth (GitHub OAuth + email codes), PostgreSQL 16, Docker Compose,
  Tailwind CSS v4, a few small vanilla JS files. No frontend framework.
- **i18n**: Arabic is the source language, English is a full translation (`locale/`). RTL and LTR layouts.

## Security

Full details in [SECURITY.md](SECURITY.md).

- **Strict Content-Security-Policy**: no inline JavaScript and no inline styles anywhere.
- **Handle ownership is proved** (Compilation Error check), and one handle belongs to one account.
- **Coaches only see their own groups**; anything else returns 404, not 403.
- **Rate limits** on handle linking and on every AI endpoint (30 hints and 20 plans per hour per user).
- **AI privacy**: only problem names, tags, ratings and group counts are sent. Never a name, email or handle,
  and never text typed by a user. The key lives only in the server's `.env`. Answers are shown as plain text.
- Secrets only in `.env`; `main` is protected (every change goes through a reviewed pull request).

## In numbers

- **108 automated tests** (the AI and Codeforces APIs are always mocked)
- **30+ pull requests**, each reviewed by a teammate before merge
- 2 languages, 4 Docker services, 0 inline scripts

## Run it locally

```bash
git clone https://github.com/radyshawer-net/darb.git && cd darb
cp .env.example .env          # set DJANGO_DEBUG=true and a POSTGRES_PASSWORD
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml exec web python manage.py migrate
docker compose -f deploy/docker-compose.yml exec web python manage.py test
```

Open <http://127.0.0.1:8000>. Email codes are printed in the `web` logs locally.
Add `AI_API_KEY=` to `.env` to turn on hints and lesson plans (they are hidden without it).
Server deployment: [deploy/DEPLOY.md](deploy/DEPLOY.md).

## Roadmap

- **Open trial** with students from our faculty, and a feedback button on every page.
- **Account page**: change email, export my data, delete my account (today the admin does it on request).
- **Coach sign-up**: request a coach account, approved by an admin (today an admin creates it).
- **"Explain this topic"**: a short AI explanation of a weak topic with one worked example, no code.
- **Hint coach**: after a wrong submission, ask what you tried and give a hint about that attempt.
- Weekly progress email for students and coaches.

## Known issues

- A toast message can overlap the menu between 640 and 700 px wide.
- A coach account with no Codeforces handle is first sent to the "link Codeforces" page.
- AI answers can be wrong; every hint and plan says so, and coaches are asked to review a plan before the session.

## Team LOGICORE

| | Role |
|---|---|
| **Rady Shawer** (team lead) | analysis engine, recommendations, AI hints and lesson plans, front-end JavaScript |
| **Mohamed** | Django backend: accounts, Codeforces sync, groups, database |
| **Salma** | product design, templates and CSS, Arabic/English UI |
| **Sameh** | Docker, deployment, nginx and Cloudflare, security review |
