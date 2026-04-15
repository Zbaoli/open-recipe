"""应用配置，使用 Pydantic Settings 管理。"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用全局配置。"""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # 数据库
    database_url: str = "postgresql+psycopg2://openrecipe:openrecipe@localhost:5433/openrecipe"

    # LLM（通过 LiteLLM 支持多种模型）
    # DeepSeek: llm_model=deepseek/deepseek-chat, llm_api_key=sk-xxx, llm_api_base=https://api.deepseek.com
    # OpenAI:   llm_model=openai/gpt-4o-mini, llm_api_key=sk-xxx
    # Ollama:   llm_model=ollama/qwen2.5, llm_api_base=http://localhost:11434
    llm_model: str = "openai/gpt-4o-mini"
    llm_api_key: str | None = None
    llm_api_base: str | None = None

    # Embedding (Ollama bge-m3)
    embedding_model: str = "bge-m3"
    embedding_base_url: str = "http://localhost:11434"
    embedding_dimension: int = 1024

    # 应用
    app_host: str = "0.0.0.0"
    app_port: int = 8001


settings = Settings()
