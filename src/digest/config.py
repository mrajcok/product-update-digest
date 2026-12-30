import logging
import logging.handlers
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    openrouter_api_key: str = "dummy"
    openrouter_summarization_model: str = "google/gemma-4-26b-a4b-it"
    openrouter_stage_summarization_model: str = ""  # falls back to openrouter_summarization_model
    openrouter_rag_model: str = ""                  # falls back to openrouter_summarization_model
    openrouter_embedding_model: str = "google/gemini-embedding-2"
    # gemini-embedding-2 produces 3072-dim vectors; update this if you switch models
    embedding_dimensions: int = 3072

    # Ollama local server (overrides OpenRouter for summarization when set)
    ollama_base_url: str = ""
    ollama_summarization_model: str = ""
    ollama_stage_summarization_model: str = ""  # falls back to ollama_summarization_model
    ollama_rag_model: str = ""                  # falls back to ollama_summarization_model

    sqlite_db_path: str = "data/product_updates.db"

    github_token: str = "dummy"
    github_repo: str = "dummy/dummy"
    github_pages_branch: str = "gh-pages"

    log_level: str = "INFO"
    max_article_age_days: int = 30
    index_page_limit: int = 10  # kept for backward compat; no longer used for index page layout
    index_per_company: int = 3
    company_page_limit: int = 30  # max articles shown on each vendor page (all are searchable in vector DB)
    max_api_retries: int = 5
    summarizer_content_chars: int
    max_source_text_chars: int
    search_score_threshold: float = 0.10
    rag_chunk_size_chars: int = 2000
    rag_chunk_overlap_chars: int = 200

    # Discord run-completion notification
    discord_notify: bool = True
    # "webhook" posts to DISCORD_WEBHOOK_URL; "hermes" invokes the hermes CLI
    discord_notify_method: str = "hermes"
    discord_webhook_url: str = ""
    discord_hermes_channel: str = "discord:#vendor-updates"
    discord_hermes_bin: str = "/home/hermes/.local/bin/hermes"


settings = Settings()  # type: ignore[call-arg]


def setup_logging() -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s:%(lineno)d: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            logging.handlers.RotatingFileHandler(
                "logs/agent.log",
                maxBytes=5 * 1024 * 1024,
                backupCount=3,
            ),
        ],
    )
