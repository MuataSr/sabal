#!/usr/bin/env python3
"""Rebuild topic_mastery from the answers table.

Why: answers recorded during mixed quizzes were filed under domain='mixed', a
bucket no report reads. The write path is fixed, but the history is not, and
topic names alone cannot attribute those rows (several domains share topic
names). answers carries question_id, so the rollup can be recomputed exactly.

Dry run by default. --apply replaces every topic_mastery row in one transaction
and refuses if the attempt total would change.

    python3 scripts/rebuild_mastery.py --db data/user_progress.db \\
        --content data/fcle.db
    python3 scripts/rebuild_mastery.py --db data/user_progress.db \\
        --content data/fcle.db --apply
"""

import argparse
import sqlite3
import sys

# The only place this mapping exists is app._DOMAIN_GETTERS. Keep it here by
# hand and fail loudly if a domain appears that this map does not know.
DOMAIN_SLUGS = {
    1: "american-democracy",
    2: "us-constitution",
    3: "founding-documents",
    4: "landmark-impact",
}


def plan(con):
    """Every (user, domain, topic) the answers table can prove.

    A question can be quarantined after it was answered; its payload still
    carries the domain and topic, so the history survives the move.
    """
    rows = con.execute(
        "SELECT a.user_id,"
        " COALESCE(qq.fcle_domain, json_extract(qn.payload, '$.fcle_domain')) AS domain_id,"
        " COALESCE(qq.topic, json_extract(qn.payload, '$.topic')) AS topic,"
        " COUNT(*) AS attempted, SUM(a.is_correct) AS correct"
        " FROM answers a"
        " LEFT JOIN q.questions qq ON qq.id = a.question_id"
        " LEFT JOIN q.questions_quarantine qn ON qn.id = a.question_id"
        " WHERE COALESCE(a.assistance_used, 0) = 0"
        # positional: "topic" is also a source column, and SQLite would group by
        # the pre-COALESCE column, splitting quarantined answers into their own row
        " GROUP BY 1, 2, 3"
    ).fetchall()
    out = []
    for user_id, domain_id, topic, attempted, correct in rows:
        slug = DOMAIN_SLUGS.get(domain_id)
        if slug is None:
            raise SystemExit(f"answer(s) for user {user_id} point at a question the bank cannot place")
        out.append((user_id, slug, topic, attempted, correct or 0))
    return out


def current_totals(con):
    row = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(total_attempted), 0), COALESCE(SUM(total_correct), 0),"
        " COALESCE(SUM(CASE WHEN domain='mixed' THEN total_attempted ELSE 0 END), 0)"
        " FROM topic_mastery"
    ).fetchone()
    return {"rows": row[0], "attempted": row[1], "correct": row[2], "mixed": row[3]}


def apply(con, rows):
    con.execute("DELETE FROM topic_mastery")
    con.executemany(
        "INSERT INTO topic_mastery (user_id, domain, topic, total_attempted, total_correct)"
        " VALUES (?, ?, ?, ?, ?)",
        rows,
    )


def selftest():
    con = sqlite3.connect(":memory:")
    con.executescript(
        "CREATE TABLE answers (id INTEGER PRIMARY KEY, user_id INTEGER, question_id INTEGER,"
        " is_correct INTEGER, assistance_used INTEGER);"
        "CREATE TABLE topic_mastery (id INTEGER PRIMARY KEY, user_id INTEGER, domain TEXT,"
        " topic TEXT, total_attempted INTEGER, total_correct INTEGER);"
    )
    con.execute("ATTACH ':memory:' AS q")
    con.execute("CREATE TABLE q.questions (id INTEGER PRIMARY KEY, fcle_domain INTEGER, topic TEXT)")
    con.execute("CREATE TABLE q.questions_quarantine (id INTEGER PRIMARY KEY, payload TEXT)")
    con.executemany("INSERT INTO q.questions VALUES (?, ?, ?)",
                    [(1, 1, "Popular sovereignty"), (2, 4, "Marbury v Madison")])
    # quarantined after the student answered it: history must survive the move.
    # id 4 shares a topic with live id 2, so the two must merge into one row.
    con.executemany("INSERT INTO q.questions_quarantine VALUES (?, ?)", [
        (3, '{"fcle_domain": 2, "topic": "Federalism"}'),
        (4, '{"fcle_domain": 4, "topic": "Marbury v Madison"}'),
    ])
    con.executemany("INSERT INTO answers (user_id, question_id, is_correct, assistance_used)"
                    " VALUES (?, ?, ?, ?)",
                    [(7, 1, 1, 0), (7, 2, 0, 0), (7, 2, 1, 0), (7, 1, 0, 1), (7, 3, 1, 0), (7, 4, 1, 0)])
    # the damage: both topics filed under one phantom domain, one assisted answer counted
    con.executemany("INSERT INTO topic_mastery (user_id, domain, topic, total_attempted, total_correct)"
                    " VALUES (?, ?, ?, ?, ?)", [(7, "mixed", "Popular sovereignty", 2, 1)])

    rows = plan(con)
    assert sorted(rows) == [
        (7, "american-democracy", "Popular sovereignty", 1, 1),
        (7, "landmark-impact", "Marbury v Madison", 3, 2),
        (7, "us-constitution", "Federalism", 1, 1),
    ], rows
    assert sum(r[3] for r in rows) == 5, rows          # assisted answer stays out
    apply(con, rows)
    totals = current_totals(con)
    assert totals == {"rows": 3, "attempted": 5, "correct": 4, "mixed": 0}, totals
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default="data/user_progress.db")
    ap.add_argument("--content", default="data/fcle.db")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        selftest()
        return 0

    con = sqlite3.connect(args.db)          # writable: this one replaces a table
    con.execute("ATTACH DATABASE ? AS q", (f"file:{args.content}?mode=ro",))
    before = current_totals(con)
    rows = plan(con)
    after_attempted = sum(r[3] for r in rows)
    after_correct = sum(r[4] for r in rows)

    print(f"before: {before['rows']} rows, {before['attempted']} attempts, "
          f"{before['correct']} correct ({before['mixed']} attempts under 'mixed')")
    print(f"planned: {len(rows)} rows, {after_attempted} attempts, {after_correct} correct")

    if after_attempted != before["attempted"]:
        print("REFUSING: the attempt total would change, so answers and the rollup disagree.")
        return 1

    if not args.apply:
        print("dry run: nothing written. Add --apply to replace topic_mastery.")
        return 0

    apply(con, rows)
    con.commit()
    after = current_totals(con)
    print(f"applied: {after['rows']} rows, {after['attempted']} attempts, "
          f"{after['correct']} correct ({after['mixed']} under 'mixed')")
    return 0


if __name__ == "__main__":
    sys.exit(main())
