"""数据管线测试 — 3 个测试覆盖导入、malformed 处理、embedding 生成。"""

import csv
import tempfile
from pathlib import Path

import pytest

from scripts.import_data import import_from_csv


def test_import_recipes():
    """正常 RecipeNLG CSV 数据应成功导入。"""
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = Path(tmpdir) / "recipes.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["title", "ingredients", "directions", "link", "source", "NER"])
            writer.writeheader()
            writer.writerow({
                "title": "Test Recipe 1",
                "ingredients": '["1 cup flour", "2 eggs"]',
                "directions": '["Mix.", "Bake."]',
                "link": "http://example.com/1",
                "source": "test",
                "NER": '["flour", "eggs"]',
            })
            writer.writerow({
                "title": "Test Recipe 2",
                "ingredients": '["chicken", "lemon"]',
                "directions": '["Cook."]',
                "link": "http://example.com/2",
                "source": "test",
                "NER": '["chicken", "lemon"]',
            })

        count = import_from_csv(csv_path, limit=10)
        assert count == 2


def test_import_handles_malformed():
    """缺少必要字段的记录应被跳过。"""
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = Path(tmpdir) / "recipes.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["title", "ingredients", "directions", "link", "source", "NER"])
            writer.writeheader()
            writer.writerow({"title": "", "ingredients": "[]", "directions": "[]", "link": "", "source": "", "NER": ""})
            writer.writerow({
                "title": "Good Recipe",
                "ingredients": '["flour"]',
                "directions": '["Mix."]',
                "link": "",
                "source": "test",
                "NER": "",
            })
            writer.writerow({"title": "", "ingredients": '["salt"]', "directions": "[]", "link": "", "source": "", "NER": ""})

        count = import_from_csv(csv_path, limit=10)
        assert count == 1


def test_embedding_generation():
    """验证 embedding 模型能正常加载和编码。"""
    from sentence_transformers import SentenceTransformer

    from open_recipe.config import settings

    model = SentenceTransformer(settings.embedding_model)
    embedding = model.encode("chicken egg recipe", normalize_embeddings=True)
    assert embedding.shape == (settings.embedding_dimension,)
    assert abs(sum(embedding**2) - 1.0) < 0.01
