import sqlite3
from pathlib import Path
import json


def ensure_schema(db_path: Path):
    """创建只包含 solution_history 的精简 DB。"""
    conn = sqlite3.connect(db_path)
    with conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS solution_history(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                algo_name TEXT,
                score REAL,
                solution TEXT,
                runningtime REAL
            );
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_algo_time ON solution_history (algo_name, runningtime);")
    return conn


def pick_best_per_algo(conn, survivor_algos):
    """从原始 DB 里按算法选出“最近的一个最优解”（score 最小，runningtime 次序补充）。"""
    results = []
    cur = conn.cursor()
    for algo in survivor_algos:
        row = cur.execute(
            """
            SELECT algo_name, score, solution, runningtime
            FROM solution_history
            WHERE algo_name = ?
            ORDER BY score ASC, runningtime DESC
            LIMIT 1
            """,
            (algo,),
        ).fetchone()
        if row:
            results.append(row)
    return results


def main():
    # 假设脚本位于 all_in_one/SISR 下
    sisr_path = Path(__file__).resolve().parent
    root_path = sisr_path.parent
    log_root = root_path / "SISR" / "log_buffer"
    out_root = root_path / "SISR" / "log_buffer_survivor"
    out_root.mkdir(parents=True, exist_ok=True)

    survivor_algos = [
        "AILS2_1day",
        "AILS2_5day",
        "AILS2_10day",
        "AILS2_20day",
    ]

    for inst_dir in sorted(log_root.iterdir()):
        if not inst_dir.is_dir():
            continue
        db_path = inst_dir / "shared.db"
        if not db_path.exists():
            continue

        try:
            conn_in = sqlite3.connect(db_path)
            rows = pick_best_per_algo(conn_in, survivor_algos)
        except Exception as e:
            print(f"[Skip] {inst_dir.name}: read error {e}")
            continue
        finally:
            try:
                conn_in.close()
            except Exception:
                pass

        if not rows:
            print(f"[Skip] {inst_dir.name}: no survivor entries")
            continue

        out_inst_dir = out_root / inst_dir.name
        out_inst_dir.mkdir(parents=True, exist_ok=True)
        out_db = out_inst_dir / "shared.db"

        try:
            conn_out = ensure_schema(out_db)
            with conn_out:
                conn_out.executemany(
                    "INSERT INTO solution_history (algo_name, score, solution, runningtime) VALUES (?, ?, ?, ?)",
                    rows,
                )
            print(f"[OK] {inst_dir.name}: saved {len(rows)} survivor solutions -> {out_db}")
        except Exception as e:
            print(f"[Fail] {inst_dir.name}: write error {e}")
        finally:
            try:
                conn_out.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()

