"""回填 NER（食材名）字段到已有记录。

用法:
    uv run python scripts/backfill_ner.py --csv data/train.csv --limit 100000
"""

import argparse
import ast
import csv
import json
from pathlib import Path

from loguru import logger
from sqlalchemy import text

from open_recipe.db import engine


def backfill_ner(csv_path: Path, limit: int | None = None, batch_size: int = 1000) -> int:
    """从 CSV 读取 NER 字段，按 title 匹配回填到数据库。"""
    logger.info(f"读取 CSV: {csv_path}")

    updates: list[dict] = []
    count = 0

    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if limit and count >= limit:
                break

            title = (row.get("title") or "").strip()
            ner_raw = row.get("NER", "[]")

            if not title:
                continue

            try:
                ner_list = ast.literal_eval(ner_raw)
                if not isinstance(ner_list, list):
                    ner_list = []
            except (ValueError, SyntaxError):
                ner_list = []

            if not ner_list:
                count += 1
                continue

            updates.append({
                "title": title,
                "ner": json.dumps(ner_list),
            })
            count += 1

            if len(updates) >= batch_size:
                _update_batch(updates)
                logger.info(f"已回填: {count}")
                updates = []

    if updates:
        _update_batch(updates)

    logger.info(f"回填完成，共处理 {count} 条")
    return count


def _update_batch(updates: list[dict]) -> None:
    """批量更新 ner 字段。"""
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE recipes SET ner = CAST(:ner AS jsonb) WHERE title = :title AND ner IS NULL"),
            updates,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="回填 NER 食材名字段")
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=1000)
    args = parser.parse_args()

    backfill_ner(args.csv, args.limit, args.batch_size)


if __name__ == "__main__":
    main()
