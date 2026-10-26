실행할 SQL 파일만 보여 주기

`uv run --with httpx --with "psycopg[binary]" --with python-dotenv python backend/db/apply_schema.py --dry-run`

DB에 SQL 요청

`uv run --with httpx --with "psycopg[binary]" --with python-dotenv python backend/db/apply_schema.py`

seed 요청

`uv run --with httpx --with "psycopg[binary]" --with python-dotenv python backend/db/apply_schema.py --seed`