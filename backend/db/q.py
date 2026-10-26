"""Read-only DB viewer for quick checks (F0-8). Run from the repo root:

  uv run python backend/db/q.py                 # list tables
  uv run python backend/db/q.py users           # rows of a table
  uv run python backend/db/q.py users -n 5      # fewer rows
  uv run python backend/db/q.py "select ..."    # any SQL

A single word is treated as a table name in public; anything else is run as SQL.
The session is read-only, so insert / update / drop are rejected by Postgres.
Needs SUPABASE_DB_URL in the repo root .env.
"""
import argparse
import os
import re
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

TABLES_SQL = (
    "select table_name, count(*) as columns from information_schema.columns "
    "where table_schema = 'public' group by table_name order by table_name"
)


def query(stmt):
    url = os.environ.get("SUPABASE_DB_URL", "").strip()
    if not url.startswith(("postgresql://", "postgres://")):
        sys.exit("SUPABASE_DB_URL must be set in .env and start with postgresql:// (Dashboard > Connect > connection string)")
    with psycopg.connect(url) as conn:
        conn.read_only = True
        cur = conn.execute(stmt)
        return [c.name for c in cur.description], cur.fetchall()


def print_table(cols, rows):
    cells = [["" if v is None else str(v) for v in r] for r in rows]
    widths = [max([len(c)] + [len(r[i]) for r in cells]) for i, c in enumerate(cols)]
    line = lambda vals: "  ".join(v.ljust(w) for v, w in zip(vals, widths))
    print(line(cols))
    print(line(["-" * w for w in widths]))
    for r in cells:
        print(line(r))
    print(f"({len(rows)} rows)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", nargs="?", help="table name, or an SQL statement. Omit to list tables")
    ap.add_argument("-n", type=int, default=20, help="max rows when target is a table (default 20)")
    args = ap.parse_args()

    if not args.target:
        stmt = TABLES_SQL
    elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", args.target):
        stmt = sql.SQL("select * from public.{} limit {}").format(sql.Identifier(args.target), sql.Literal(args.n))
    else:
        stmt = args.target
    try:
        print_table(*query(stmt))
    except psycopg.Error as e:
        sys.exit(f"{type(e).__name__}: {e}".strip())


if __name__ == "__main__":
    main()
