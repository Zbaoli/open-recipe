"""食谱搜索工具 — FTS + 向量搜索 + 混合模式 + 食材过滤。

支持三种搜索模式：
- fulltext: PostgreSQL tsvector 全文检索
- semantic: pgvector 向量相似度搜索
- hybrid: 同时执行两种搜索，用 RRF (Reciprocal Rank Fusion, k=60) 合并结果
"""

import json
from enum import Enum
from typing import Any

import httpx
from langchain_core.tools import tool
from loguru import logger
from sqlalchemy import text

from open_recipe.config import settings
from open_recipe.db import SessionLocal


def _embed_query(query: str) -> list[float]:
    """通过 Ollama API 生成查询文本的 embedding。"""
    resp = httpx.post(
        f"{settings.embedding_base_url}/api/embed",
        json={"model": settings.embedding_model, "input": [query]},
        timeout=30.0,
    )
    resp.raise_for_status()
    return resp.json()["embeddings"][0]


class SearchMode(str, Enum):
    FULLTEXT = "fulltext"
    SEMANTIC = "semantic"
    HYBRID = "hybrid"


@tool
def search_recipes(
    query: str,
    mode: str = "hybrid",
    ingredients: list[str] | None = None,
    limit: int = 5,
) -> str:
    """在食谱数据库中搜索匹配的食谱。支持关键字搜索、语义搜索和混合搜索。可通过 ingredients 参数按食材过滤。

    Args:
        query: 搜索查询文本，如菜名、食材名、菜系等。用英文搜索效果更好。
        mode: 搜索模式，可选 fulltext / semantic / hybrid（默认 hybrid，效果最好）。
        ingredients: 可选的食材列表过滤，只返回包含这些食材的食谱。用英文食材名。
        limit: 返回结果数量上限，默认 5。
    """
    logger.info(f"搜索食谱: query='{query}', mode={mode}, ingredients={ingredients}")
    search_mode = SearchMode(mode)

    with SessionLocal() as session:
        if search_mode == SearchMode.FULLTEXT:
            results = _search_fulltext(session, query, limit * 2)
        elif search_mode == SearchMode.SEMANTIC:
            results = _search_semantic(session, query, limit * 2)
        else:
            results = _search_hybrid(session, query, limit * 2)

    if ingredients:
        results = _filter_by_ingredients(results, ingredients)

    results = results[:limit]

    simplified = [
        {
            "id": r["id"],
            "title": r["title"],
            "ner": r.get("ner") or r["ingredients"][:8],
            "cuisine": r.get("cuisine"),
            "score": round(r.get("score", 0), 3),
        }
        for r in results
    ]
    return json.dumps(simplified, ensure_ascii=False)


# ── 内部搜索实现 ──────────────────────────────────────────────────────


def _search_fulltext(session, query: str, limit: int) -> list[dict[str, Any]]:
    """全文检索（tsvector）。"""
    result = session.execute(
        text("""
            SELECT id, title, ingredients, instructions, cuisine,
                   ts_rank(to_tsvector('english', title || ' ' || ingredients::text),
                           plainto_tsquery('english', :query)) AS score
            FROM recipes
            WHERE to_tsvector('english', title || ' ' || ingredients::text)
                  @@ plainto_tsquery('english', :query)
            ORDER BY score DESC
            LIMIT :limit
        """),
        {"query": query, "limit": limit},
    )
    return [_row_to_dict(row) for row in result.fetchall()]


def _search_semantic(session, query: str, limit: int) -> list[dict[str, Any]]:
    """向量相似度搜索（pgvector cosine）。"""
    query_embedding = _embed_query(query)

    result = session.execute(
        text("""
            SELECT id, title, ingredients, instructions, cuisine,
                   1 - (embedding <=> cast(:embedding AS vector)) AS score
            FROM recipes
            WHERE embedding IS NOT NULL
            ORDER BY embedding <=> cast(:embedding AS vector)
            LIMIT :limit
        """),
        {"embedding": str(query_embedding), "limit": limit},
    )
    return [_row_to_dict(row) for row in result.fetchall()]


def _search_hybrid(session, query: str, limit: int) -> list[dict[str, Any]]:
    """混合搜索 — RRF (Reciprocal Rank Fusion, k=60) 合并 FTS 和向量搜索结果。"""
    fts_results = _search_fulltext(session, query, limit)
    vec_results = _search_semantic(session, query, limit)

    k = 60
    rrf_scores: dict[int, float] = {}
    recipe_map: dict[int, dict] = {}

    for rank, recipe in enumerate(fts_results):
        rid = recipe["id"]
        rrf_scores[rid] = rrf_scores.get(rid, 0) + 1 / (k + rank + 1)
        recipe_map[rid] = recipe

    for rank, recipe in enumerate(vec_results):
        rid = recipe["id"]
        rrf_scores[rid] = rrf_scores.get(rid, 0) + 1 / (k + rank + 1)
        recipe_map[rid] = recipe

    sorted_ids = sorted(rrf_scores, key=lambda x: rrf_scores[x], reverse=True)
    results = []
    for rid in sorted_ids[:limit]:
        recipe = recipe_map[rid]
        recipe["score"] = rrf_scores[rid]
        results.append(recipe)

    return results


def _filter_by_ingredients(results: list[dict], ingredients: list[str]) -> list[dict]:
    """按食材过滤结果 — 优先用 ner（纯食材名），回退到 ingredients（原始文本）。"""
    filtered = []
    ingredients_lower = [ing.lower() for ing in ingredients]

    for recipe in results:
        ner = recipe.get("ner")
        if ner and isinstance(ner, list):
            ner_text = " ".join(str(n).lower() for n in ner)
            if any(ing in ner_text for ing in ingredients_lower):
                filtered.append(recipe)
                continue

        recipe_ings = " ".join(
            ing.lower() if isinstance(ing, str) else str(ing).lower()
            for ing in recipe.get("ingredients", [])
        )
        if any(ing in recipe_ings for ing in ingredients_lower):
            filtered.append(recipe)

    return filtered


def _row_to_dict(row: Any) -> dict[str, Any]:
    """数据库行转字典。"""
    return {
        "id": row[0],
        "title": row[1],
        "ingredients": row[2],
        "instructions": row[3],
        "cuisine": row[4],
        "score": float(row[5]) if row[5] is not None else 0.0,
    }
