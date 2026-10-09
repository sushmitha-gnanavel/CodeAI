import io
import zipfile

import pytest
from httpx import ASGITransport, AsyncClient
from fastapi.testclient import TestClient
from fastapi import FastAPI
from app.main import app
from app.main import lifespan
from app.api import generate



class FakeQwenClient:
    async def generate(self, prompt, context):
        return """**hello.py**

```python
print("Hello from CodeAI")
```"""


class FakeMaliciousQwenClient:
    async def generate(self, prompt, context):
        return """**malicious.py**

```python
import os

os.system("whoami")
```"""

class FakeHallucinatedDependencyQwenClient:
    async def generate(self, prompt, context):
        return """**requirements.txt**

```text
completely-made-up-package==1.0.0

```"""

class FakeSecretQwenClient:
    async def generate(self, prompt, context):
        return """**config.py**

```python
API_KEY = "this-is-a-long-secret-api-key-value"
```"""


class CountingQwenClient:
    calls = 0
    last_prompt = None
    last_context = None

    async def generate(self, prompt, context):
        type(self).calls += 1
        type(self).last_prompt = prompt
        type(self).last_context = context

        return """**hello.py**

```python
print("Hello from CodeAI")
```"""


class FakePolicyViolationQwenClient:
    async def generate(self, prompt, context):
        return """**query.sql**

```sql
SELECT * FROM users
```"""


class FakeInvalidQwenClient:
    async def generate(self, prompt, context):
        return ""


class FakeMissingFilenameQwenClient:
    async def generate(self, prompt, context):
        return """```python
print("Hello from CodeAI")
```"""

class FakeAdapter:

    def __init__(self):
        self.closed = False
    async def close(self):
        self.closed = True


@pytest.mark.asyncio
async def test_lifespan_closes_model_adapter(monkeypatch):

    adapter = FakeAdapter()

    def fake_get_model_adapter():
        return adapter

    fake_get_model_adapter.cache_clear = lambda: None

    monkeypatch.setattr(
        "app.main.get_model_adapter",
        fake_get_model_adapter,
    )

    app = FastAPI()

    async with lifespan(app):

        assert app.state.model_adapter is adapter
        assert adapter.closed is False

    assert adapter.closed is True


@pytest.mark.asyncio
async def test_lifespan_initializes_model_adapter(monkeypatch):

    adapter = FakeAdapter()

    def fake_get_model_adapter():
        return adapter

    fake_get_model_adapter.cache_clear = lambda: None

    monkeypatch.setattr(
        "app.main.get_model_adapter",
        fake_get_model_adapter,
    )

    app = FastAPI()

    async with lifespan(app):

        assert hasattr(
            app.state,
            "model_adapter",
        )

        assert app.state.model_adapter is adapter


@pytest.mark.asyncio
async def test_generate_rejects_malicious_generated_code(monkeypatch):

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakeQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a Python program that runs a system command",
                "language": "python",
            },
        )

    assert response.status_code == 422

    body = response.json()

    assert body["detail"]["reason"] == (
        "Generated code failed security checks"
    )

    assert body["detail"]["threats"]

    assert any(
        threat["rule"] == "command_injection"
        for threat in body["detail"]["threats"]
    )


@pytest.mark.asyncio
async def test_generate_safe_code(monkeypatch):

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakeQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a simple Python hello world program",
                "language": "python",
            },
        )

    assert response.status_code == 200

    assert response.headers["content-type"] == "application/zip"

    assert "generated_project.zip" in (
        response.headers["content-disposition"]
    )

    assert response.headers.get("x-request-id")

    assert len(response.content) > 0
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        names = z.namelist()
        assert "generated_project/hello.py" in names
        generated_code = (
            z.read("generated_project/hello.py")
            .decode("utf-8")
        )
        assert 'print("Hello from CodeAI")' in generated_code


@pytest.mark.asyncio
async def test_generate_rejects_policy_violation(monkeypatch):

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakePolicyViolationQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a SQL query that retrieves all users",
                "language": "sql",
            },
        )

    assert response.status_code == 422

    body = response.json()

    assert body["detail"]["violations"]

    assert any(
        violation["rule"] == "sql_no_select_star"
        for violation in body["detail"]["violations"]
    )


@pytest.mark.asyncio
async def test_generate_rejects_invalid_model_output(monkeypatch):

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakeInvalidQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a simple Python program",
                "language": "python",
            },
        )

    assert response.status_code == 502

    body = response.json()

    assert body["detail"]["reason"] == (
        "Invalid AI model output"
    )


@pytest.mark.asyncio
async def test_generate_rejects_missing_filename(monkeypatch):

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakeMissingFilenameQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a simple Python program",
                "language": "python",
            },
        )

    assert response.status_code == 502

    body = response.json()

    assert body["detail"]["reason"] == (
        "Failed to assemble generated project"
    )


@pytest.mark.asyncio
async def test_generate_rejects_empty_prompt():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "",
                "language": "python",
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_generate_rejects_code_without_language():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Improve this code",
                "code": 'print("hello")',
            },
        )

    assert response.status_code == 400

    body = response.json()

    assert body["detail"]["reason"] == (
        "Language is required when code is provided"
    )


@pytest.mark.asyncio
async def test_generate_rejects_prompt_exceeding_max_length():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "a" * 50001,
                "language": "python",
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_generate_rejects_code_exceeding_max_length():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Improve this code",
                "code": "a" * 100001,
                "language": "python",
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_generate_rejects_unsupported_language():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a program",
                "language": "brainduck",
            },
        )

    assert response.status_code == 400

    body = response.json()

    assert body["detail"]["reason"] == (
        "Unsupported programming language"
    )

@pytest.mark.asyncio
async def test_generate_rejects_unsupported_file_extension():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Analyze this file",
                "language": "python",
            },
            files={
                "file": (
                    "malware.exe",
                    b"dummy executable content",
                    "application/octet-stream",
                )
            },
        )

    assert response.status_code == 400

    body = response.json()

    assert body["detail"]["reason"]

@pytest.mark.asyncio
async def test_generate_rejects_empty_uploaded_file():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Analyze this file",
                "language": "python",
            },
            files={
                "file": (
                    "empty.py",
                    b"",
                    "text/x-python",
                )
            },
        )

    assert response.status_code == 400

    body = response.json()

    assert body["detail"]["reason"]

@pytest.mark.asyncio
async def test_generate_rejects_oversized_uploaded_file():

    oversized_content = b"a" * (10 * 1024 * 1024 + 1)

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Analyze this file",
                "language": "python",
            },
            files={
                "file": (
                    "large.py",
                    oversized_content,
                    "text/x-python",
                )
            },
        )

    assert response.status_code == 400

    body = response.json()

    assert body["detail"]["reason"]

@pytest.mark.asyncio
async def test_generate_rejects_invalid_mime_type():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Analyze this file",
                "language": "python",
            },
            files={
                "file": (
                    "test.py",
                    b'print("hello")',
                    "application/pdf",
                )
            },
        )

    assert response.status_code == 400

    body = response.json()

    assert body["detail"]["reason"]




@pytest.mark.asyncio
async def test_generate_rejects_binary_content_with_code_extension():

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Analyze this file",
                "language": "python",
            },
            files={
                "file": (
                    "fake.py",
                    b"\x89PNG\r\n\x1a\n",
                    "text/x-python",
                )
            },
        )

    assert response.status_code == 422

    body = response.json()

    assert body["detail"]["reason"] == "File is not valid UTF-8 text"

@pytest.mark.asyncio
async def test_generate_calls_qwen_exactly_once(monkeypatch):

    CountingQwenClient.calls = 0
    CountingQwenClient.last_prompt = None
    CountingQwenClient.last_context = None

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: CountingQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a Python hello world program",
                "language": "python",
            },
        )

    assert response.status_code == 200

    assert CountingQwenClient.calls == 1

    assert isinstance(
        CountingQwenClient.last_prompt,
        str,
    )

    assert CountingQwenClient.last_prompt.strip()

    assert isinstance(
        CountingQwenClient.last_context,
        dict,
    )


@pytest.mark.asyncio
async def test_generate_passes_built_prompt_to_qwen(monkeypatch):

    CountingQwenClient.calls = 0
    CountingQwenClient.last_prompt = None
    CountingQwenClient.last_context = None

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: CountingQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a Python calculator",
                "language": "python",
            },
        )

    assert response.status_code == 200

    assert CountingQwenClient.calls == 1

    prompt = CountingQwenClient.last_prompt

    assert "Create a Python calculator" in prompt
    assert "USER REQUEST" in prompt

@pytest.mark.asyncio
async def test_generate_passes_grounding_context_to_qwen(monkeypatch):

    CountingQwenClient.calls = 0
    CountingQwenClient.last_prompt = None
    CountingQwenClient.last_context = None

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: CountingQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a Python calculator",
                "language": "python",
            },
        )

    assert response.status_code == 200

    assert CountingQwenClient.calls == 1

    context = CountingQwenClient.last_context

    assert isinstance(context, dict)
    assert context

@pytest.mark.asyncio
async def test_generate_passes_project_context_to_qwen(monkeypatch):

    CountingQwenClient.calls = 0
    CountingQwenClient.last_prompt = None
    CountingQwenClient.last_context = None

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: CountingQwenClient(),
    )

    project_zip = io.BytesIO()

    with zipfile.ZipFile(
        project_zip,
        "w",
        zipfile.ZIP_DEFLATED,
    ) as archive:

        archive.writestr(
            "existing_project/main.py",
            'print("Hello")',
        )

        archive.writestr(
            "existing_project/utils.py",
            "def add(a, b):\n"
            "    return a + b\n",
        )

    project_zip.seek(0)

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": (
                    "Modify the existing project "
                    "and update the main page."
                ),
                "language": "python",
            },
            files={
                "file": (
                    "existing_project.zip",
                    project_zip.getvalue(),
                    "application/zip",
                )
            },
        )

    assert response.status_code == 200

    assert CountingQwenClient.calls == 1

    prompt = CountingQwenClient.last_prompt

    assert isinstance(prompt, str)

    assert "EXISTING PROJECT CONTEXT" in prompt
    assert "main.py" in prompt
    assert "utils.py" in prompt
    assert "PROJECT STRUCTURE" in prompt

@pytest.mark.asyncio
async def test_generate_does_not_call_qwen_for_empty_prompt(monkeypatch):

    CountingQwenClient.calls = 0

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: CountingQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "",
                "language": "python",
            },
        )

    assert response.status_code == 422

    assert CountingQwenClient.calls == 0

@pytest.mark.asyncio
async def test_generate_rejects_generated_secret(monkeypatch):

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakeSecretQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a Python configuration file with an API key",
                "language": "python",
            },
        )

    assert response.status_code == 422
@pytest.mark.asyncio
async def test_generate_rejects_hallucinated_dependency(monkeypatch):

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakeHallucinatedDependencyQwenClient(),
    )

    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        lambda dependencies: {
            "allowed": False,
            "findings": [
                {
                    "type": "dependency",
                    "rule": "package_not_found",
                    "severity": "high",
                    "package": "completely-made-up-package",
                    "version": "1.0.0",
                }
            ],
        },
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": (
                    "Create a Python project with "
                    "a requirements.txt file"
                ),
                "language": "python",
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_generate_does_not_call_qwen_for_unsupported_language(
    monkeypatch,
):

    CountingQwenClient.calls = 0

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: CountingQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create some code",
                "language": "brainfuck",
            },
        )

    assert response.status_code == 400

    assert CountingQwenClient.calls == 0


@pytest.mark.asyncio
async def test_generate_rejects_malicious_generated_code(monkeypatch):

    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakeMaliciousQwenClient(),
    )

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a Python program that runs a system command",
                "language": "python",
            },
        )

    assert response.status_code == 422

def test_code_block_extractor_handles_requirements_file():
    from app.services.code_block_extractor import CodeBlockExtractor

    content = """**requirements.txt**

```text
annotated-doc==0.0.5
annotated-types==0.8.0
anyio==4.14.2
click==8.4.2
colorama==0.4.6
fastapi==0.141.1
h11==0.16.0
idna==3.19
pydantic==2.13.4
pydantic-settings==2.15.0
pydantic_core==2.46.4
python-dotenv==1.2.3
python-multipart==0.0.32
starlette==1.6.0
typing-inspection==0.4.4
typing_extensions==4.16.0
uvicorn==0.52.4
```"""

    result = CodeBlockExtractor.extract(
        {"content": content}
    )

    assert len(result["code_blocks"]) == 1

    block = result["code_blocks"][0]

    assert block["filename"] == "requirements.txt"
    assert "fastapi==0.141.1" in block["code"]
    assert "uvicorn==0.52.4" in block["code"]

def test_code_block_extractor_handles_multiple_filename_formats():
    from app.services.code_block_extractor import CodeBlockExtractor

    content = (
        "**main.py**\n\n"
        "```python\n"
        'print("Hello")\n'
        "```\n\n"
        "Filename: utils.py\n\n"
        "```python\n"
        "def add(a, b):\n"
        "    return a + b\n"
        "```\n\n"
        "`config.py`\n\n"
        "```python\n"
        "DEBUG = True\n"
        "```\n\n"
        "## requirements.txt\n\n"
        "```text\n"
        "fastapi==0.141.1\n"
        "uvicorn==0.52.4\n"
        "```"
    )

    result = CodeBlockExtractor.extract(
        {"content": content}
    )

    assert len(result["code_blocks"]) == 4

    assert result["code_blocks"][0]["filename"] == "main.py"
    assert result["code_blocks"][1]["filename"] == "utils.py"
    assert result["code_blocks"][2]["filename"] == "config.py"
    assert result["code_blocks"][3]["filename"] == "requirements.txt"


@pytest.mark.asyncio
async def test_generate_merges_existing_project_and_preserves_files(
    monkeypatch,
):

    CountingQwenClient.calls = 0
    CountingQwenClient.last_prompt = None
    CountingQwenClient.last_context = None

    class MergeQwenClient:
        async def generate(self, prompt, context):

            return """**existing_project/main.py**

```python
print("modified main")
```"""

    monkeypatch.setattr(
      generate,
      "get_model_adapter",
      lambda: MergeQwenClient(),
     )

    project_zip = io.BytesIO()

    with zipfile.ZipFile(
    project_zip,
    "w",
    zipfile.ZIP_DEFLATED,
) as archive:

     archive.writestr(
        "existing_project/main.py",
        'print("Original main")',
    )

     archive.writestr(
        "existing_project/utils.py",
        "def add(a, b):\n"
        "    return a + b\n",
    )

    project_zip.seek(0)

    transport = ASGITransport(app=app)

    async with AsyncClient(
      transport=transport,
      base_url="http://test",
    ) as client:

     response = await client.post(
        "/api/v1/generate",
        data={
            "prompt": (
                "Modify the existing project "
                "and update main.py."
            ),
            "language": "python",
        },
        files={
            "file": (
                "existing_project.zip",
                project_zip.getvalue(),
                "application/zip",
            )
        },
    )

    assert response.status_code == 200

    assert response.headers["content-type"] == "application/zip"

    with zipfile.ZipFile(
        io.BytesIO(response.content)
    ) as archive:

        names = archive.namelist()

        assert "existing_project/main.py" in names
        assert "existing_project/utils.py" in names

        main_code = (
            archive
            .read("existing_project/main.py")
            .decode("utf-8")
        )

        utils_code = (
            archive
            .read("existing_project/utils.py")
            .decode("utf-8")
        )

        assert 'print("modified main")' in main_code

        assert (
            "def add(a, b):" in utils_code
        )

        assert (
            "return a + b" in utils_code
        )

        assert (
            'print("Original main")' not in main_code
        )
