from typing import Any

from ollama import AsyncClient

from app.ai.model_adapter import (
    ModelAdapter,
    ModelGenerationError,
)


class QwenClient(ModelAdapter):
    """
    Ollama-backed Qwen model client.

    Responsible only for communicating with
    the local Ollama model.
    """

    def __init__(
        self,
        model_name: str = "qwen2.5-coder:7b",
        host: str = "http://127.0.0.1:11434",
    ):
        self.model_name = model_name

        self.client = AsyncClient(
            host=host,
        )

    async def generate(
        self,
        prompt: str,
        context: dict[str, Any],
    ) -> str:
        """
        Generate code using Qwen through Ollama.
        """

        if not isinstance(prompt, str) or not prompt.strip():
            raise ModelGenerationError(
                "Model prompt cannot be empty"
            )

        try:
            response = await self.client.chat(
                model=self.model_name,
                messages=[
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],
            )

            message = response.message

            if message is None:
                raise ModelGenerationError(
                    "Ollama returned no message"
                )

            content = message.content

            if not isinstance(content, str) or not content.strip():
                raise ModelGenerationError(
                    "Ollama returned empty model output"
                )

            return content.strip()

        except ModelGenerationError:
            raise

        except Exception as exc:
            raise ModelGenerationError(
                f"Qwen generation failed: {str(exc)}"
            ) from exc

    async def close(self) -> None:
        """
        Close the underlying Ollama HTTP client.
        """

        close_method = getattr(
            self.client,
            "close",
            None,
        )

        if close_method is None:
            return

        result = close_method()

        if hasattr(result, "__await__"):
            await result