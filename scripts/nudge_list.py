#!/usr/bin/env python3
"""Who has stopped practising, for a human nudge.

Read-only: opens the runtime DB with mode=ro, writes nothing, sends nothing.
The app is never imported, so importing this cannot create or migrate a schema.

    python3 scripts/nudge_list.py --db data/user_progress.db --days 7
    python3 scripts/nudge_list.py --selftest
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone

URGENT_DAYS = 21
PAST_EXAM_GRACE_DAYS = 7


def _internal_emails():
    """The app's own concept: founder and test accounts that never count as students."""
    return {e.strip().lower() for e in os.environ.get("PILOT_INTERNAL_EMAILS", "").split(",") if e.strip()}


def collect(con, days, now=None, internal=None):
    """Users who have gone quiet, worst first.

    'Quiet' means no answer in `days`, or no answer at all. A student with an
    exam inside URGENT_DAYS and zero answers sorts to the top: that is a call,
    not an email. Exams that passed more than a week ago drop off, because there
    is nothing left to nudge.
    """
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    internal = internal if internal is not None else _internal_emails()
    con.row_factory = sqlite3.Row
    users = con.execute(
        "SELECT id, display_name, email, exam_date,"
        " (SELECT COUNT(*) FROM answers a WHERE a.user_id = u.id) answers,"
        " (SELECT MAX(a.answered_at) FROM answers a WHERE a.user_id = u.id) last_answer"
        " FROM users u WHERE u.is_anonymous = 0 ORDER BY u.created_at"
    ).fetchall()

    out = []
    for u in users:
        if (u["email"] or "").lower() in internal:
            continue
        last = u["last_answer"]
        gap = (now - datetime.fromisoformat(last)).days if last else None
        if u["answers"] and gap is not None and gap < days:
            continue
        exam_days = _days_until(u["exam_date"], now)
        if exam_days is not None and exam_days < -PAST_EXAM_GRACE_DAYS:
            continue
        weakest = [
            r["topic"]
            for r in con.execute(
                "SELECT topic FROM topic_mastery"
                " WHERE user_id = ? AND total_attempted >= 1 AND domain != 'mixed'"
                " ORDER BY (1.0 * total_correct / total_attempted) ASC, total_attempted DESC"
                " LIMIT 3",
                (u["id"],),
            )
        ]
        out.append({
            "id": u["id"],
            "name": u["display_name"] or "Student",
            "email": u["email"] or "",
            "gap": gap,
            "answers": u["answers"],
            "exam_days": exam_days,
            "weakest": weakest,
            "urgent": exam_days is not None and 0 <= exam_days <= URGENT_DAYS and u["answers"] == 0,
        })
    out.sort(key=lambda r: (not r["urgent"], r["gap"] is None, -(r["gap"] or 0)))
    return out


def _days_until(date_str, now):
    if not date_str:
        return None
    try:
        return (datetime.strptime(date_str, "%Y-%m-%d").date() - now.date()).days
    except (ValueError, TypeError):
        return None


def _mask(email):
    local, _, domain = (email or "").partition("@")
    if not local:
        return ""
    return local[:2] + "*" * max(1, len(local) - 2) + "@" + domain


def render(rows, show_emails=False):
    if not rows:
        return "No dormant students. Everyone with an account has answered recently."
    lines = [
        "| Student | Exam | Last answer | Answers | Weakest measured topics |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        exam = "none" if r["exam_days"] is None else (
            "TODAY" if r["exam_days"] == 0 else
            f"{r['exam_days']}d" if r["exam_days"] > 0 else "past"
        )
        last = "never" if r["gap"] is None else f"{r['gap']}d ago"
        who = f"{r['name']} ({r['email'] if show_emails else _mask(r['email'])})"
        if r["urgent"]:
            who = "**" + who + "**"
        topics = ", ".join(r["weakest"]) or "no measured topics"
        lines.append(f"| {who} | {exam} | {last} | {r['answers']} | {topics} |")
    urgent = [r for r in rows if r["urgent"]]
    if urgent:
        lines.append("")
        lines.append(f"{len(urgent)} with an exam inside {URGENT_DAYS} days and zero answers.")
    return "\n".join(lines)


def selftest():
    """Prove the filter and the sort against a fixture built in memory."""
    con = sqlite3.connect(":memory:")
    con.executescript(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, display_name TEXT, email TEXT,"
        " exam_date TEXT, is_anonymous INTEGER DEFAULT 0, created_at TEXT);"
        "CREATE TABLE answers (id INTEGER PRIMARY KEY, user_id INTEGER, answered_at TEXT);"
        "CREATE TABLE topic_mastery (id INTEGER PRIMARY KEY, user_id INTEGER, domain TEXT,"
        " topic TEXT, total_attempted INTEGER, total_correct INTEGER);"
    )
    now = datetime(2026, 12, 8, 12, 0, 0)
    con.executemany(
        "INSERT INTO users (id, display_name, email, exam_date, is_anonymous, created_at)"
        " VALUES (?, ?, ?, ?, 0, '2026-11-01')",
        [
            (1, "Idle", "idle@example.com", None),
            (2, "Recent", "recent@example.com", None),
            (3, "ExamSoon", "soon@example.com", "2026-12-20"),
            (4, "Bot", "bot@example.com", None),
            (5, "Past", "past@example.com", "2026-11-01"),
            (6, "Founder", "founder@example.com", None),
        ],
    )
    con.execute("UPDATE users SET is_anonymous = 1 WHERE id = 4")
    con.execute("INSERT INTO answers (user_id, answered_at) VALUES (2, '2026-12-07T10:00:00')")
    con.execute("INSERT INTO answers (user_id, answered_at) VALUES (1, '2026-10-01T10:00:00')")
    con.executemany(
        "INSERT INTO topic_mastery (user_id, domain, topic, total_attempted, total_correct)"
        " VALUES (?, 'landmark-impact', ?, ?, ?)",
        [(1, "Civil Rights Act 1964", 4, 1), (1, "Marbury v Madison", 4, 4)],
    )

    rows = collect(con, days=7, now=now, internal={"founder@example.com"})
    names = [r["name"] for r in rows]
    assert "Recent" not in names, names
    assert "Bot" not in names, names
    assert "Past" not in names, names
    assert "Founder" not in names, names
    assert names[0] == "ExamSoon", names          # urgent sorts first
    assert set(names) == {"ExamSoon", "Idle"}, names
    idle = next(r for r in rows if r["name"] == "Idle")
    assert idle["weakest"][0] == "Civil Rights Act 1964", idle
    table = render(rows)
    assert "TODAY" not in table and "zero answers" in table, table
    print("selftest ok")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default="data/user_progress.db")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--emails", action="store_true", help="show full addresses")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    con = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    print(render(collect(con, args.days), show_emails=args.emails))
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
