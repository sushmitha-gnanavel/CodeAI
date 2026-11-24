from pydantic import AnyHttpUrl, ConfigDict, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "CodeAI"
    API_VERSION: str = "v1"

        # PostgreSQL database configuration
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "codeai_workflows"
    DB_USER: str = "postgres"
    DB_PASSWORD: str = ""

    # Input limits
    MAX_PROMPT_LENGTH: int = 50000
    MAX_CODE_LENGTH: int = 100000


    MAX_FILE_SIZE: int = 10 * 1024 * 1024
    MAX_FILES: int = 10

    # ZIP archive security limits
    MAX_ARCHIVE_FILES: int = 100
    MAX_ARCHIVE_EXTRACTED_SIZE: int = 10 * 1024 * 1024
    MAX_ARCHIVE_COMPRESSION_RATIO: int = 100

    # Extracted-content validation limits
    MAX_EXTRACTED_FILES: int = 100
    MAX_TOTAL_EXTRACTED_SIZE: int = 10 * 1024 * 1024


    # Supported code/text extensions
    ALLOWED_CODE_EXTENSIONS: set[str] = {
        ".py",
        ".js",
        ".ts",
        ".java",
        ".cs",
        ".cpp",
        ".c",
        ".go",
        ".php",
        ".rb",
        ".rs",
        ".html",
        ".css",
        ".json",
        ".xml",
        ".yaml",
        ".yml",
        ".md",
        ".txt",
        ".pyc",
        ".sql",
        ".sh",
    }

    ALLOWED_IMAGE_EXTENSIONS: set[str] = {
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
    }

    ALLOWED_ARCHIVE_EXTENSIONS: set[str] = {
        ".zip",
    }

    # AI model configuration
    MODEL_PROVIDER: str = "qwen"
    QWEN_MODEL_NAME: str = "qwen2.5-coder:7b"
    OLLAMA_HOST: str = "http://127.0.0.1:11434"
    QWEN_VISION_MODEL_NAME: str = "qwen2.5vl:7b"

    @field_validator("MODEL_PROVIDER")
    @classmethod
    def validate_model_provider(cls, value: str) -> str:
        value = value.strip().lower()

        if not value:
            raise ValueError(
                "MODEL_PROVIDER cannot be empty"
            )

        supported_providers = {"qwen"}

        if value not in supported_providers:
            raise ValueError(
                f"Unsupported MODEL_PROVIDER: {value}. "
                f"Supported providers: {sorted(supported_providers)}"
            )

        return value

    @field_validator("QWEN_MODEL_NAME")
    @classmethod
    def validate_qwen_model_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError(
                "QWEN_MODEL_NAME cannot be empty"
            )

        return value

    @field_validator("OLLAMA_HOST")
    @classmethod
    def validate_ollama_host(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError(
                "OLLAMA_HOST cannot be empty"
            )

        try:
            parsed_url = AnyHttpUrl(value)
        except Exception as exc:
            raise ValueError(
                "OLLAMA_HOST must be a valid HTTP or HTTPS URL"
            ) from exc

        return str(parsed_url).rstrip("/")

    model_config = ConfigDict(
    env_file=".env",
    extra="ignore",
)


settings = Settings()
