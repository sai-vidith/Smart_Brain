"""All settings, read from the environment or a .env file."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # The AI model. Any OpenAI-compatible server works (Groq, vLLM, Ollama).
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_api_key: str = ""
    groq_api_key: str = ""  # same as llm_api_key; kept so old .env files still work
    llm_model: str = "openai/gpt-oss-120b"

    # Optional search engines. Scout works without them, on open indexes only.
    marginalia_api_key: str = "public"
    brave_api_key: str = ""
    searxng_url: str = ""

    # Some sites, Wikipedia among them, give bots more room if they say who runs them. Example: "https://your-site.in"
    bot_contact: str = ""

    cors_origins: list[str] = ["http://localhost:3000"]
    data_dir: str = "./data"
    chromium_path: str = ""

    # Limits that keep one small server alive.
    max_active_runs: int = 2
    run_minutes: int = 15
    max_queued_runs: int = 20
    max_browsers: int = 3
    runs_per_ip_per_hour: int = 10
    trusted_proxy_hops: int = 0  # 1 on Render, which adds one X-Forwarded-For entry

    # Local development only: "host:port" entries the safety guard lets through.
    allow_private: list[str] = []

    @property
    def api_key(self) -> str:
        return self.llm_api_key or self.groq_api_key


settings = Settings()
