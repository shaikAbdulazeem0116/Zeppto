from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]


def statements(path: Path):
    text = "\n".join(
        line for line in path.read_text(encoding="utf-8").splitlines()
        if not line.lstrip().startswith("--")
    )
    return [block.strip() for block in text.split(";") if block.strip()]


def main() -> int:
    connection = duckdb.connect(database=":memory:")
    for statement in statements(ROOT / "sql" / "prepare_views.sql"):
        connection.execute(statement)
    queries = statements(ROOT / "sql" / "answers.sql")
    if len(queries) != 12:
        raise RuntimeError(f"Expected 12 answer queries; found {len(queries)}")
    for number, query in enumerate(queries, start=1):
        result = connection.execute(query).fetchdf()
        print(f"Q{number}:\n{result.to_string(index=False)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
