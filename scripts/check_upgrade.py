"""Check an ERP backup against the new schema without modifying the backup."""
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import main


def check(source):
    with TemporaryDirectory() as tmp, closing(
        sqlite3.connect(source.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    ) as original:
        main.DB = Path(tmp) / "upgrade.db"
        with closing(sqlite3.connect(main.DB)) as copy:
            original.backup(copy)
        for attempt in (1, 2):
            main.initialize()
            with closing(sqlite3.connect(main.DB)) as db:
                assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
                assert not db.execute("PRAGMA foreign_key_check").fetchall()
                existing = {r[0] for r in original.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                for table in sorted(existing - {"sessions"}):
                    if not table.isidentifier():
                        raise ValueError("Unexpected table name")

                    columns = ",".join('"' + r[1].replace('"', '""') + '"' for r in original.execute(f"PRAGMA table_info({table})"))
                    query = f"SELECT {columns} FROM {table} ORDER BY rowid"
                    assert db.execute(query).fetchall() == original.execute(query).fetchall(), table
                for pid, stock in original.execute("SELECT id, stock FROM products"):
                    got = db.execute("SELECT COALESCE(SUM(qty),0) FROM stocks WHERE product_id=?", (pid,))
                    assert got.fetchone()[0] == stock, pid
                print(f"Pass {attempt}: historical rows, balances and foreign keys match")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
