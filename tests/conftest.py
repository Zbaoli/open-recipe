"""测试 fixtures — 提供测试数据。"""

import json

import pytest
from sqlalchemy import text

from open_recipe.db import SessionLocal, init_db


@pytest.fixture
def sample_recipes():
    """插入测试用的 sample 食谱数据。"""
    init_db()

    recipes = [
        {
            "title": "Classic Scrambled Eggs",
            "ingredients": json.dumps(["2 eggs", "1 tbsp butter", "salt", "pepper"]),
            "instructions": "Beat eggs. Melt butter in pan. Cook eggs, stirring gently.",
            "cuisine": "American",
        },
        {
            "title": "Tomato Egg Stir Fry",
            "ingredients": json.dumps(["3 eggs", "2 tomatoes", "1 tsp sugar", "salt", "oil"]),
            "instructions": "Beat eggs and fry. Cook tomatoes. Combine.",
            "cuisine": "Chinese",
        },
        {
            "title": "Chicken Lemon Garlic Pasta",
            "ingredients": json.dumps(["chicken breast", "lemon juice", "3 garlic cloves", "pasta", "olive oil"]),
            "instructions": "Cook pasta. Sear chicken. Make lemon garlic sauce. Toss together.",
            "cuisine": "Italian",
        },
        {
            "title": "Vegetable Soup",
            "ingredients": json.dumps(["carrot", "celery", "onion", "potato", "vegetable broth"]),
            "instructions": "Chop vegetables. Simmer in broth for 30 minutes.",
            "cuisine": "American",
        },
        {
            "title": "Banana Pancakes",
            "ingredients": json.dumps(["1 banana", "2 eggs", "1/4 cup oats"]),
            "instructions": "Mash banana. Mix with eggs and oats. Cook on griddle.",
            "cuisine": "American",
        },
    ]

    with SessionLocal() as session:
        for recipe in recipes:
            session.execute(
                text("""
                    INSERT INTO recipes (title, ingredients, instructions, cuisine)
                    VALUES (:title, :ingredients::jsonb, :instructions, :cuisine)
                """),
                recipe,
            )
        session.commit()

    return recipes
