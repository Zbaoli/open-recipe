# Open Recipe — 智能对话式美食助手

基于 RecipeNLG 数据集（~230万条食谱）的个性化食谱推荐应用。通过自然语言对话搜索食谱、获取推荐。

## 技术栈

- **后端:** FastAPI + LangGraph + LiteLLM + SQLAlchemy 2.0
- **数据库:** PostgreSQL 16 + pgvector（全文搜索 + 向量搜索）
- **前端:** Vue 3 + Vite + TypeScript
- **Embedding:** paraphrase-multilingual-MiniLM-L12-v2（支持中英文跨语言检索）

## 快速开始

### 1. 启动数据库

```bash
docker compose up -d
```

### 2. 安装依赖

```bash
# 后端
uv sync

# 前端
cd web && npm install
```

### 3. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入 LLM API key
```

### 4. 导入数据

```bash
# 方式一：从 CSV 文件导入（先导 10 万条）
uv run python scripts/import_data.py --csv /path/to/RecipeNLG_dataset.csv --limit 100000

# 方式二：从 HuggingFace 直接加载（需要 uv add datasets）
uv run python scripts/import_data.py --huggingface --limit 100000

# 生成 embedding
uv run python scripts/generate_embeddings.py
```

### 5. 启动应用

```bash
# 后端（终端 1）
uv run python -m open_recipe.app

# 前端（终端 2）
cd web && npm run dev
```

访问 http://localhost:5173

## 架构

```
Vue 前端 → FastAPI (/api/chat SSE) → LangGraph Agent → Tools → PostgreSQL + pgvector
```

Agent 通过 tool-use 模式调用两个工具：
- `search_recipes` — 全文/语义/混合搜索 + 食材过滤
- `get_recipe` — 获取食谱详情

## 测试

```bash
# 需要 PostgreSQL 运行
uv run pytest tests/ -v
```
