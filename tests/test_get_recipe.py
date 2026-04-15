"""获取食谱详情测试 — 2 个测试覆盖 valid/invalid ID。"""

import json

from sqlalchemy import text

from open_recipe.db import SessionLocal
from open_recipe.tools.get_recipe import get_recipe


def test_get_recipe_valid_id(sample_recipes):
    """有效 ID 应返回完整食谱信息。"""
    with SessionLocal() as session:
        result = session.execute(text("SELECT id FROM recipes LIMIT 1"))
        recipe_id = result.scalar()
    assert recipe_id is not None

    data = json.loads(get_recipe.invoke({"recipe_id": recipe_id}))
    assert "title" in data
    assert "ingredients" in data
    assert isinstance(data["ingredients"], list)


def test_get_recipe_invalid_id(sample_recipes):
    """无效 ID 应返回 error。"""
    data = json.loads(get_recipe.invoke({"recipe_id": 999999}))
    assert "error" in data
