# FCLE Study Buddy — Project Status

**Last Updated:** 2026-11-13 by Ann-E-Hermes
**Project Path:** `/home/papichulo/sabal` (OG Rig), deployed at `/opt/fcle-study-app` (droplet)
**Current Phase:** **Live** — deployed at https://fcle.mu2.solutions (Sabal droplet, gunicorn)

---

## Recent Changes

- **2026-12-08 — Kelsey's account removed and the mixed-domain defect fixed.** Her pass is proven;
  the account was exported first (5 sessions, 35 answers, 27 mastery rows, 35 review rows, 19
  baselines, plus the user row) to the OG Rig at
  `~/.hermes/cache/scratch/kelsey-export-20261208.json`, then deleted: 8 accounts remain.
  Write path: any quiz slug that is not a domain (`mixed`, `review`) now credits
  `topic_mastery` to the question's real domain. History: `scripts/rebuild_mastery.py` rebuilt
  the rollup from `answers`, keeping 152 attempts and 115 correct with 0 rows left under
  `'mixed'` (69 attempts redistributed). Verified on CC, whose nine answers were all mixed and
  whose per-domain readiness now reads 100/50/100/0 instead of 0/0/0/0.
  Backups: `pre-rebuild-apply2-20261208.db` (used), `pre-mastery-rebuild-20261208.db`.
- **2026-12-08 — UX pass (deployed ee11a17).** Page counters now ignore crawlers and empty user
  agents, so the funnel means people. Onboarding hands straight into the diagnostic, which can
  finish early after five answers. The dashboard's next action is the due-review queue when
  something is waiting, and otherwise carries the topic its own sentence names. Recommendations
  use measured accuracy instead of `random.choice`. Signup copy now says the student is already
  signed in. Public practice offers an account after five questions. Dormant-student list:
  `scripts/nudge_list.py`, delivered daily at 07:00 by Hermes cron `38c2d6640eea`.
  Pre-deploy DB backup: `data/backups/pre-deploy-20261208.db`.
- **2026-12-08 — usage reality check.** 9 accounts, 5 have ever answered. Zero practice answers
  since Nov 13. Review mode shipped and unused: 180 cards due across five students. One new
  account (Fati, Nov 21, exam Dec 8, never practised).
- **2026-11-13 — review mode + since-diagnostic card (deployed 75f8b49).** `/quiz/review`
  serves the cards `review_queue` says are due through the normal quiz flow; `/stats` shows the
  due count and a raw diagnostic-vs-practice comparison. Both tables were written on every
  answer and read by no page: 165 rows were due and unreachable. Review answers now credit the
  question's real domain instead of a phantom `review` domain. Domain colours now reach the
  progress page. Pre-deploy DB backup: `data/backups/pre-deploy-20261113.db`.
- **Open item (not started):** `topic_mastery` files mixed-quiz answers under `domain='mixed'`,
  which is 48% of all practice answers, so per-domain readiness understates mixed practice. The
  fix is a write-path change plus a rebuild of `topic_mastery` from `answers`; needs approval.

---

## What Is This

A web-based study app for the Florida Civic Literacy Exam (FCLE). Students practice multiple-choice questions across 4 civic literacy domains with adaptive feedback modes (quiz, hint, teach). Tracks progress, mastery, and spaced review.

---

## Database Status

**Question DB:** `data/fcle.db` — 2,350 questions, zero nulls, zero duplicates

| Domain | Count |
|--------|-------|
| D1 — American Democracy | 779 |
| D2 — U.S. Constitution | 556 |
| D3 — Founding Documents | 515 |
| D4 — Landmark Impact | 500 |

- All 2,350 questions have `wrong_explanations` populated (per-choice "why this is wrong" text)
- All explanations verified clean (68 mismatched explanations fixed May 14)
- Question types: MCQ with A/B/C/D, distractors grounded in real misconceptions
- **Distractor rebalance (Sep 17):** every question now has ≥1 distractor length-matched to the correct answer — eliminates the "longest answer is correct" test-taking heuristic (previously exploitable on ~66% of items). 40 compound/overlong correct answers (>400 chars) trimmed to single-idea form.

**User Progress DB:** `data/user_progress.db`
- Tables: users, quiz_sessions, answers, topic_mastery, review_queue, diagnostic_baselines, tutor_messages, active_quizzes
- **Auth model (Sep 6, 2026): registered users ONLY — no anonymous accounts.** 141 legacy anonymous rows + child data purged; DB is a clean slate (0 users at purge). Every user has a 32-char `access_token` (dashboard link).

---

## App Stack

| Component | Details |
|-----------|---------|
| Backend | Flask, `app.py` (~1,500 lines) |
| Templates | 22 HTML templates in `templates/` |
| CSS | `static/css/fcle.css` + `app.css` (Template A navy/gold) |
| Port | 5002, host 0.0.0.0, debug=False |
| Dependencies | Flask, python3 stdlib, requests — no heavy frameworks |

---

## Feature Checklist

- [x] 4-domain + mixed review quiz mode
- [x] 10/25/50 question count options
- [x] 3 confidence-based feedback modes (quiz / hint / teach)
- [x] Per-choice explanation breakdown (added May 14)
  - Each answer shown as a card with letter badge, correct/wrong indicator, and individual explanation
  - Wrong answers show strikethrough with "why this is wrong" text
  - Teach mode shows all 4 choices; quiz/hint modes show only relevant ones
- [x] Spaced repetition review queue
- [x] Topic mastery tracking
- [x] Diagnostic baseline quiz
- [x] User accounts — **ORDER-faithful: email + display name registration, NO password; personal dashboard link (`/?token=...`) is the login**
- [x] Stats dashboard
- [x] Settings page
- [x] Clean navbar (trimmed to brand + login/logout only, May 14)
- [x] Editorial print-style CSS (non-AI-slop design)
- [x] Cloudflare tunnel tested (May 14 — accessible from external network)

---

## Recent Changes

### Sep 17, 2026 — Distractor rebalance + production deploy

- **Distractor length rebalance:** regenerated wrong answers so every question has ≥1 distractor reaching the correct answer's length — removes the "pick the longest answer" heuristic (~66% of items previously exploitable). ~1,510 questions rebalanced via DeepSeek Flash.
- **Compound-answer trim:** 40 correct answers >400 chars (worst 734) rewritten to single-idea form (~250-350 chars).
- **Deployed to production** (https://fcle.mu2.solutions) with a pre-write DB backup; verified 2,350 questions live, max answer length now 399.

### Sep 15, 2026 — UI regression fixes + drop redundant legacy.css — commits `e794d25` `5fa030b` `4daa6a3`

- **Fixed invisible primary buttons** (`.btn-a-primary` navy-on-navy): the `.a-shell a` global link color was overriding button text (specificity 0,1,1 vs 0,1,0). Scoped to `.a-shell a:not([class*="btn"])`.
- **Fixed submit-btn cursor**: `#submit-btn` showed `cursor:not-allowed` even when enabled; now not-allowed only on `:disabled`.
- **Added missing CSS vars** `--surface` + `--text-secondary` (used by diagnostic/stimulus pages but never defined).
- **Dropped `legacy.css`** — verified a strict subset of `fcle.css` (0 missing selectors, 0 value diffs). Load order is now `fcle.css` → `app.css`.
- **Design direction (Mister K):** Template A (`app.css` navy/gold) is Sabal's final look. The Editorial design (`fcle.css` cream/forest/burgundy) is to be **preserved for a future OER app** — archive it, don't delete it, when migrating fully onto Template A.

### Sep 6, 2026 — ORDER-faithful auth (registered-only, no anonymous users) — commit `ee5ef9f`

Mister K directive: no anonymous users; visitors must register, then get a personal dashboard link automatically (ORDER-portal model). Full rebuild:

- **Anonymous auto-create removed.** `/` redirects anonymous → `/login?next=/`; no silent user rows on any visit.
- **Registration = email + display name only (no password).** New account gets a 32-char `access_token`; post-registration `/registered` handoff page shows the personal dashboard link (`/?token=...`) with Copy Link + Go to My Dashboard CTA.
- **Login = email only** (no password): returning users re-receive their dashboard link.
- **Token resolution:** session first, then `?token=` query param, then `access_token` cookie — ORDER style. Stale/anonymous session ids are dropped, never honored.
- **Tutor routes gated:** `/tutor`, `/tutor/chat`, `/tutor/history` now require login.
- **Schema:** `users.access_token` + unique index; `db.init_db()` runs at import so gunicorn/wsgi also migrate (not just `python3 app.py`).
- **Purged 141 legacy anonymous users + child data** (approved by Mister K) — DB clean at 0 users.
- **Template bug fixes:** `current_user` is a dict so `.is_authenticated` was always falsy (Settings showed logged-out branch; onboarding redirect dead) — fixed to dict-safe checks; added missing `/settings/exam-date` POST route; new users get `onboarding_done=1` so registration lands straight on the dashboard.
- **Email leg:** `_try_email_dashboard_link()` sends the link only when `SMTP_HOST`/`SMTP_PORT`/`SMTP_FROM`/`SMTP_USER`/`SMTP_PASS` env vars exist. No SMTP creds configured yet (Mister K will add at deploy). On-screen link is the only delivery channel until then; the page only says "emailed" when a send actually succeeds.

### May 14, 2026

1. **Per-choice explanation breakdown** — replaced wall-of-text explanation with individual answer cards showing why each choice is right or wrong. Uses `wrong_explanations` data from DB.
2. **Fixed 68 mismatched explanations** — questions where explanation didn't match correct_answer; all corrected.
3. **Navbar cleanup** — removed Home/Stats/Settings links from top navbar (they're in the footer); kept only brand name + login/logout.
4. **Tunnel tested** — cloudflared quick tunnel confirmed app works over public internet.

---

## Remaining Roadmap

- [ ] **PWA support** — service worker + manifest.json for install-to-homescreen
- [x] **Cloud deployment** — live on the Sabal droplet (https://fcle.mu2.solutions)
- [ ] **Mobile polish** — verify responsive layout on small screens
- [x] **Data cleanup** — stray generation/diagnostic scripts removed (Sep 17)
- [x] **Production WSGI** — gunicorn via systemd `fcle-study-app`

---

## Key Files

| File | Purpose |
|------|---------|
| `app.py` | Main Flask application (routes, quiz logic, auth) |
| `kb.py` | Question loading from SQLite |
| `db.py` | User progress DB operations |
| `templates/base.html` | Base layout (navbar, footer, nav drawer) |
| `templates/registered.html` | Post-registration / returning-user handoff — shows the personal dashboard link (`/?token=...`), Copy Link + Go to My Dashboard (added Sep 6, 2026) |
| `templates/login.html` / `signup.html` | Email-only auth pages (no password) |
| `templates/quiz.html` | Quiz UI + feedback breakdown |
| `templates/results.html` | Quiz results summary |
| `static/css/fcle.css` | Main stylesheet (editorial style) |
| `data/fcle.db` | Question database (2,350 questions) |
| `data/user_progress.db` | User accounts + progress tracking |

---

## 2026-10-14 — OER posture locked, signup gate removed, instrumentation added

**Mister K's ruling:** Sabal is 100% OER, permanently — no paid edition, no
paywall, no revenue. Everything that smelled like a paid pilot came out of the
student-facing product.

- **No student is refused a seat.** `PILOT_SIGNUP_CAP` defaults to unset (uncapped)
  and prod now runs uncapped. The seat machinery is kept only as an emergency
  brake for the $6 droplet, and its page was rewritten to talk about server
  capacity rather than a "pilot cohort". No student-facing template mentions a
  pilot cohort any more (pinned by test).
- **Wrinkle loop (`POST /report-question`).** A collapsed "Something wrong with
  this question?" control on the quiz feedback page. Reports land in
  `question_reports` with the reason, the note, the domain and **the option the
  student picked** — the field that makes a "the marked answer looks wrong"
  report diagnosable. Read and triage at `/admin/reports?key=...` (CSV export,
  mark-resolved).
- **Funnel (`/admin/funnel?key=...`).** Discovery-to-product counts derived
  entirely from existing rows: registered, onboarding done, started a quiz,
  answered a question, returned on another day, active in 7 days, plus `?src=`
  attribution and open reports.
- **Aggregate page counters.** `page_views(day, page, hits)` for `landing`,
  `signup`, `registered` only. No IP, no cookie, no user id — this is what
  separates "nobody came" from "they came, hit a wall, and left".
- **Base for the next decision:** 2,350 questions, 7 accounts, 137 answers all
  time. The question the instrumentation answers is whether that is a discovery
  problem or a product problem.
- Tests: `tests/test_oer_instrumentation.py`, 16 new. Full suite 174 passed,
  1 skipped.
- Docs: DEPLOY.md updated (cap default, admin surfaces, counters, OER posture).

---

## 2026-10-15 — Findability: crawl surfaces, share cards, and the searching language

**Why:** after the OER reframe, the goal is usage rather than conversion, and a live audit showed
the site was crawlable in name only. `/robots.txt` and `/sitemap.xml` both 404, no canonical, no
Open Graph or Twitter tags, no structured data, and **the page never once said "Florida Civic
Literacy Exam"** (zero occurrences) or "practice test" while the pages outranking it say both.
SERP reality at the time: `fclepracticetest.com` first, `civicliteracyprep.com` third with
"100% Free & Open Access. No account creation required", plus FLDOE and a wall of college library guides.

- **Shipped `b1ee06a`:** `/robots.txt` (allows the door, Disallows every student surface by name),
  `/sitemap.xml` (three public URLs only), canonical + Open Graph + Twitter card + WebApplication and
  FAQPage JSON-LD, and `static/img/sabal-og-card.png` (1200x630) so a shared link is not a bare URL.
  The public origin is **pinned** (`PUBLIC_BASE_URL`), not sniffed, because nginx terminates TLS and
  the app sees http behind it. `og:title`/`og:description` are the approved title and description
  verbatim, enforced by test, so a share tag cannot smuggle in a claim.
- **Shipped `b1fbb4b` (copy approved by Mister K):** title now leads with "FCLE Practice Test", a hero
  lede sentence names the exam, the meta description names it, and two FAQ entries answer real search
  questions ("Is there a free FCLE practice test?", "How many questions are on the FCLE?" with the
  publicly documented 80-question / 48-to-pass facts). Exam-name mentions went 0 to 8. No outcome
  promises, no invented precision, "FCLE-style" and the 2,000+ floor intact.
- **Shipped `25dfed7`:** the sitemap's `lastmod` was reporting 2026-09-13 (it read
  `MAX(created_at)` from the bank) while the bank had been rebuilt and the page had changed. It is
  now the newest real mtime of the files that build the page, capped at today, with tests for both
  the stale and the future-dated failure modes.
- **Licence now stated on the site** (footer + JSON-LD `license`): CC BY-NC-SA 4.0 content,
  Apache-2.0 code, plus the no-affiliation line. This was **Required** by OER Commons and previously
  the licence existed only in the repo, where neither a student nor a reviewer looks.
- All three deployed to the droplet and verified live (robots 200, sitemap with the right lastmod,
  eight exam-name mentions on the landing, Tupelo untouched, zero journal errors). Suite 205 passed,
  1 skipped.
- **Date note:** this work happened 2026-10-15; the session's context header read 2026-10-14 and was a
  day stale. Verified against NTP, Google's HTTP Date header and the droplet, which agree.
- **Open:** indexing itself (Search Console submission or a DNS TXT record) needs Mister K's account;
  the OER directory submissions are prepared in `~/.hermes/workspace/sabal-oer-submissions/LISTING-KIT.md`
  (MERLOT and OER Commons ready, FLVC passed by Mister K, LibreTexts is the wrong shape); the two
  font families still load from Google's CDN, which the app's own privacy promise argues against.

---

## 2026-10-22 — OER Commons: barrier removed, re-review requested

- **Oct 15:** submitted by Mister K through *Submit from Web*, using `OER-COMMONS-SUBMISSION.md`.
- **Oct 16:** declined. **Chris Adcock** (Metadata Librarian, ISKME) named the reason: the Openness
  section of their collection policy excludes resources that require personal information or an
  account for access, "even when the resource is free and openly licensed." The barrier was the email
  gate after two try-it questions.
- **Fix shipped and live:** `/practice` is open to anyone (four domains plus `/mixed`) with no
  account, no email address, no cookie and nothing stored. A free account remains but is optional and
  only adds saved scores, the readiness view and the study coach. Licence stated in footer and JSON-LD.
- **Oct 22:** Mister K sent the re-review request to `info@oercommons.org` (draft:
  `2026-10-22-OER-COMMONS-EMAIL.md`), then replied in-thread to Chris
  (`2026-10-22-REPLY-TO-CHRIS.md`, shortened to ~120 words on his KISS ruling). **Awaiting their
  answer on resubmit vs reopen.**
- **Verified live immediately before sending:** six practice routes 200; `Set-Cookie` on `/practice`
  zero; anonymous `POST /practice/landmark-impact/answer` 200 and graded with the explanation; both
  licence strings on the landing HTML; production bank 2,099 questions.
- **MERLOT:** verified live from this box on 2026-10-16 and stands.
- **Open:** the Quality section's **Portability** requirement (format usable without proprietary
  tools; no downloadable or modifiable copy of the bank exists). No export built; decision with
  Mister K.
- **Correction on record:** the Oct 16 claim that the published listing carried a wrong GitHub URL was
  inference about a page that could not be read (login shell, then 403); see
  `2026-10-16-listing-verification-correction.md`.
