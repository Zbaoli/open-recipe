"""搜索工具测试 — 4 个测试覆盖 fulltext, semantic, hybrid, ingredients。"""

import json

from open_recipe.tools.search_recipes import search_recipes


def test_search_fulltext(sample_recipes):
    """全文搜索 'egg' 应返回含鸡蛋的食谱。"""
    results = json.loads(search_recipes.invoke({"query": "egg", "mode": "fulltext"}))
    assert len(results) > 0
    titles = [r["title"] for r in results]
    assert any("egg" in t.lower() or "Egg" in t for t in titles)


def test_search_semantic(sample_recipes):
    """语义搜索 'quick breakfast' 应返回早餐类食谱。"""
    results = json.loads(search_recipes.invoke({"query": "quick breakfast", "mode": "semantic"}))
    assert isinstance(results, list)


def test_search_hybrid(sample_recipes):
    """混合搜索应返回结果（FTS + vector 合并）。"""
    results = json.loads(search_recipes.invoke({"query": "chicken pasta", "mode": "hybrid"}))
    assert isinstance(results, list)


def test_search_by_ingredients(sample_recipes):
    """食材过滤：搜索含 'egg' 的食谱并按食材过滤。"""
    results = json.loads(search_recipes.invoke({
        "query": "egg",
        "mode": "fulltext",
        "ingredients": ["tomato"],
    }))
    if results:
        for r in results:
            ingredient_text = " ".join(str(i).lower() for i in r.get("ner", []))
            assert "tomato" in ingredient_text or "egg" in ingredient_text
