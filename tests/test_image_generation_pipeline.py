from io import BytesIO
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


class FakeVisionAdapter:
    def __init__(self):
        self.received_image = None
        self.received_filename = None

    async def analyze_image(
        self,
        image_bytes,
        filename,
        context=None,
    ):
        self.received_image = image_bytes
        self.received_filename = filename

        return (
            "A simple login page with a centered login form, "
            "email input, password input, and blue Login button."
        )

    async def close(self):
        pass


class FakeModelAdapter:
    def __init__(self):
        self.received_prompt = None

    async def generate(self, prompt, context):
        self.received_prompt = prompt

        # Escape triple quotes inside raw string if using markdown fences
        return (
            "**app.py**\n\n"
            "```python\n"
            'print("Login page generated from image")\n'
            "```"
        )


def create_test_png():
    image = Image.new("RGB", (200, 100), "white")

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)

    return buffer


def test_image_to_code_generation_pipeline(monkeypatch):
    vision_adapter = FakeVisionAdapter()
    model_adapter = FakeModelAdapter()

    monkeypatch.setattr(
        "app.api.generate.get_vision_adapter",
        lambda: vision_adapter,
    )

    monkeypatch.setattr(
        "app.api.generate.get_model_adapter",
        lambda: model_adapter,
    )

    image = create_test_png()

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a web page based on this image",
                "language": "python",
            },
            files={
                "file": (
                    "login.png",
                    image,
                    "image/png",
                )
            },
        )

    assert response.status_code == 200

    # Vision model received the image.
    assert isinstance(
        vision_adapter.received_image,
        bytes,
    )

    assert len(vision_adapter.received_image) > 0

    assert vision_adapter.received_filename == "login.png"

    # Vision description reached the coder model.
    assert model_adapter.received_prompt is not None

    assert (
        "A simple login page with a centered login form"
        in model_adapter.received_prompt
    )

    # Original user prompt also reached the coder model.
    assert (
        "Create a web page based on this image"
        in model_adapter.received_prompt
    )

    # API returned a ZIP project.
    assert response.headers["content-type"] == "application/zip"

    with ZipFile(BytesIO(response.content)) as archive:
     filenames = archive.namelist()

     assert "generated_project/app.py" in filenames

     generated_code = archive.read(
        "generated_project/app.py"
    ).decode("utf-8")

     assert (
        'print("Login page generated from image")'
        in generated_code
    )