from app.security.dependency_scanner import DependencyScanner


def test_extracts_requirements():
    code_blocks = [
        {
            "filename": "requirements.txt",
            "code": """
fastapi==0.141.1
uvicorn==0.52.4
pydantic==2.13.4
""",
        }
    ]

    result = DependencyScanner.scan(code_blocks)

    assert result["allowed"] is True
    assert result["findings"] == []

    assert result["dependencies"] == [
        {
            "name": "fastapi",
            "version": "0.141.1",
        },
        {
            "name": "uvicorn",
            "version": "0.52.4",
        },
        {
            "name": "pydantic",
            "version": "2.13.4",
        },
    ]


def test_ignores_comments_and_empty_lines():
    code_blocks = [
        {
            "filename": "requirements.txt",
            "code": """
# Web framework

fastapi==0.141.1

# Server
uvicorn==0.52.4
""",
        }
    ]

    result = DependencyScanner.scan(code_blocks)

    assert result["allowed"] is True
    assert len(result["dependencies"]) == 2


def test_detects_invalid_requirement():
    code_blocks = [
        {
            "filename": "requirements.txt",
            "code": """
fastapi==0.141.1
this is not a valid requirement
uvicorn==0.52.4
""",
        }
    ]

    result = DependencyScanner.scan(code_blocks)

    assert result["allowed"] is False

    assert any(
        finding["rule"] == "invalid_requirement"
        for finding in result["findings"]
    )


def test_ignores_unsupported_files():
    code_blocks = [
        {
            "filename": "main.py",
            "code": """
import fastapi
print("Hello")
""",
        }
    ]

    result = DependencyScanner.scan(code_blocks)

    assert result["allowed"] is True
    assert result["dependencies"] == []
    assert result["findings"] == []


def test_empty_code_blocks():
    result = DependencyScanner.scan([])

    assert result["allowed"] is True
    assert result["dependencies"] == []
    assert result["findings"] == []


def test_invalid_input_type():
    try:
        DependencyScanner.scan(None)

        assert False, "Expected ValueError"

    except ValueError as exc:
        assert str(exc) == "Code blocks must be a list"