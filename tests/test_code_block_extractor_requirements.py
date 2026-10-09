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