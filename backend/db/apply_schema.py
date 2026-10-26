"""Apply the SQL files in backend/db/ to the Supabase project (F0-8).

Run from the repo root (nothing is added to pyproject.toml):

  uv run --with httpx --with "psycopg[binary]" --with python-dotenv python backend/db/apply_schema.py --dry-run
  uv run --with httpx --with "psycopg[binary]" --with python-dotenv python backend/db/apply_schema.py

Set ONE of these in the repo root .env (see .env.example):
  SUPABASE_ACCESS_TOKEN  personal access token. SQL is sent over HTTPS to the Supabase Management API.
                         The project ref is taken from SUPABASE_URL.
  SUPABASE_DB_URL        Postgres connection string. SQL runs in one transaction (all or nothing).
If both are set, SUPABASE_DB_URL is used.

The SQL files are idempotent (create ... if not exists), so running again is safe.
The "dev reset" block at the end of 001_schema.sql is commented out and is never run by this script.
"""
import argparse
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = Path(__file__).parent
load_dotenv(ROOT / ".env")

CHECK_SQL = "select table_name from information_schema.tables where table_schema = 'public' order by 1"
INSPECT_SQL = (
    "select table_name, column_name, data_type, is_nullable from information_schema.columns "
    "where table_schema = 'public' order by table_name, ordinal_position"
)


def project_ref() -> str:
    url = os.environ.get("SUPABASE_URL", "")
    host = urlparse(url).hostname or ""
    if not host.endswith(".supabase.co"):
        sys.exit("SUPABASE_URL is missing or not like https://<project-ref>.supabase.co")
    return host.split(".")[0]


def run_db(sql: str, fetch: bool = False):
    import psycopg

    url = os.environ["SUPABASE_DB_URL"].strip()
    if not url.startswith(("postgresql://", "postgres://")):
        sys.exit("SUPABASE_DB_URL must start with postgresql:// (Dashboard > Connect > connection string), "
                 "not the https:// project URL. The https:// address belongs in SUPABASE_URL.")
    with psycopg.connect(url) as conn:   # commits on success, rolls back on error
        cur = conn.execute(sql)
        return cur.fetchall() if fetch else None


def run_api(sql: str, fetch: bool = False):
    import httpx

    r = httpx.post(
        f"https://api.supabase.com/v1/projects/{project_ref()}/database/query",
        headers={"Authorization": f"Bearer {os.environ['SUPABASE_ACCESS_TOKEN']}"},
        json={"query": sql},
        timeout=60,
    )
    if r.status_code >= 300:
        sys.exit(f"Supabase API error {r.status_code}: {r.text[:500]}")
    return r.json() if fetch else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", help="SQL files to apply (default: every backend/db/*.sql in name order)")
    ap.add_argument("--dry-run", action="store_true", help="only show what would run, do not connect")
    ap.add_argument("--inspect", action="store_true", help="read-only: list the tables and columns that already exist in public")
    ap.add_argument("--seed", action="store_true", help="after the schema files, also apply backend/db/seeds/*.sql (dev sample data)")
    args = ap.parse_args()

    files = [Path(f) for f in args.files] or sorted(SQL_DIR.glob("*.sql"))
    if args.seed and not args.files:
        files += sorted((SQL_DIR / "seeds").glob("*.sql"))
    if not files:
        sys.exit("no .sql files found")

    if os.environ.get("SUPABASE_DB_URL"):
        run, via = run_db, "direct Postgres connection (SUPABASE_DB_URL)"
    elif os.environ.get("SUPABASE_ACCESS_TOKEN"):
        run, via = run_api, f"Supabase Management API (project {project_ref()})"
    else:
        run, via = None, "none (set SUPABASE_DB_URL or SUPABASE_ACCESS_TOKEN in .env)"

    print(f"via: {via}")
    if args.inspect:
        if run is None:
            sys.exit("no way to reach the database. Set SUPABASE_DB_URL or SUPABASE_ACCESS_TOKEN in .env")
        rows = run(INSPECT_SQL, fetch=True) or []
        tables: dict[str, list[str]] = {}
        for r in rows:
            t, c, d, n = (r["table_name"], r["column_name"], r["data_type"], r["is_nullable"]) if isinstance(r, dict) else r
            tables.setdefault(t, []).append(f"{c} {d}{'' if n == 'YES' else ' not null'}")
        if not tables:
            print("public has no tables")
        for t, cols in tables.items():
            print(f"\n{t}")
            for c in cols:
                print(f"  - {c}")
        return
    for f in files:
        sql = f.read_text(encoding="utf-8")
        n = sum(1 for s in sql.split(";") if s.strip() and not all(l.strip().startswith("--") or not l.strip() for l in s.splitlines()))
        print(f"  {f.name}: {n} statements")
    if args.dry_run:
        print("dry run: nothing was sent")
        return
    if run is None:
        sys.exit("no way to reach the database. Set SUPABASE_DB_URL or SUPABASE_ACCESS_TOKEN in .env")

    for f in files:
        run(f.read_text(encoding="utf-8"))
        print(f"applied {f.name}")
    tables = run(CHECK_SQL, fetch=True)
    names = [t["table_name"] if isinstance(t, dict) else t[0] for t in (tables or [])]
    print("tables in public:", ", ".join(names))


if __name__ == "__main__":
    main()
