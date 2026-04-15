"""获取食谱详情工具。"""

import json

from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import select

from open_recipe.db import SessionLocal
from open_recipe.models import Recipe


@tool
def get_recipe(recipe_id: int) -> str:
    """按 ID 获取食谱完整信息，包括食材列表和烹饪步骤。

    Args:
        recipe_id: 食谱 ID
    """
    logger.info(f"获取食谱详情: id={recipe_id}")

    with SessionLocal() as session:
        result = session.execute(select(Recipe).where(Recipe.id == recipe_id))
        recipe = result.scalar_one_or_none()

    if recipe is None:
        logger.warning(f"食谱不存在: id={recipe_id}")
        return json.dumps({"error": f"食谱 ID {recipe_id} 不存在"})

    return json.dumps({
        "id": recipe.id,
        "title": recipe.title,
        "ingredients": recipe.ingredients,
        "ner": recipe.ner,
        "instructions": recipe.instructions,
        "cuisine": recipe.cuisine,
        "prep_time": recipe.prep_time,
        "source_url": recipe.source_url,
    }, ensure_ascii=False)
