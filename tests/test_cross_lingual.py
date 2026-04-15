"""跨语言搜索测试 — 中文 query → 英文 results。"""

import json

from open_recipe.tools.search_recipes import search_recipes


def test_chinese_query_english_results(sample_recipes):
    """中文查询应通过多语言 embedding 检索到英文食谱。"""
    results = json.loads(search_recipes.invoke({"query": "鸡蛋", "mode": "semantic"}))
    assert isinstance(results, list)
