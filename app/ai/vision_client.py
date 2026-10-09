from typing import Any

from ollama import AsyncClient

from app.ai.vision_adapter import VisionAdapter, VisionGenerationError


class QwenVisionClient(VisionAdapter):
    def __init__(
        self,
        model_name: str = "qwen2.5vl:7b",
        host: str = "http://127.0.0.1:11434",
    ):
        self.model_name = model_name
        self.client = AsyncClient(host=host)

    async def analyze_image(
        self,
        image_bytes: bytes,
        filename: str | None,
        context: dict[str, Any] | None = None,
    ) -> str:

        if not isinstance(image_bytes, bytes) or not image_bytes:
            raise VisionGenerationError(
                "Image bytes cannot be empty"
            )

        prompt = (
            "Analyze this image for a code-generation system.\n\n"
            "Describe the visual information that would help a "
            "software developer reproduce or implement what is "
            "shown in the image.\n\n"
            "Focus on:\n"
            "- UI layout\n"
            "- components\n"
            "- visible text\n"
            "- colors and visual hierarchy\n"
            "- spacing and alignment\n"
            "- buttons and controls\n"
            "- forms\n"
            "- navigation\n"
            "- tables or cards\n"
            "- responsive/layout characteristics\n"
            "- other implementation-relevant visual details\n\n"
            "Do not generate source code.\n"
            "Return a clear textual description only."
        )

        if filename:
            prompt += f"\n\nImage filename: {filename}"

        try:
            response = await self.client.chat(
                model=self.model_name,
                messages=[
                    {
                        "role": "user",
                        "content": prompt,
                        "images": [image_bytes],
                    }
                ],
            )

            message = response.message

            if message is None:
                raise VisionGenerationError(
                    "Ollama returned no vision message"
                )

            content = message.content

            if not isinstance(content, str) or not content.strip():
                raise VisionGenerationError(
                    "Ollama returned empty vision output"
                )

            return content.strip()

        except VisionGenerationError:
            raise

        except Exception as exc:
            raise VisionGenerationError(
                f"Vision generation failed: {str(exc)}"
            ) from exc

    async def close(self) -> None:
        close_method = getattr(self.client, "close", None)

        if close_method is None:
            return

        result = close_method()

        if hasattr(result, "__await__"):
            await result
