import json

from app.security.security_gateway import SecurityGateway


def test_existing_project_source_does_not_block_request():
    payload = {
        "prompt": "Modify the existing project",
        "sources": [
            {
                "type": "source_file",
                "path": "app/config.py",
                "language": "python",
                "content": 'password = "example-password-123"',
            }
        ],
        "existing_project": {
            "project_name": "existing_project",
            "files": [
                {
                    "path": "app/config.py",
                    "content": 'password = "example-password-123"',
                }
            ],
        },
    }

    result = SecurityGateway.inspect(
        json.dumps(payload)
    )

    assert result["allowed"] is True
    assert result["checks"]["code_security"] == "passed"


def test_direct_code_with_security_threat_is_blocked():
    payload = {
        "prompt": "Generate code",
        "sources": [
            {
                "type": "direct_code",
                "language": "python",
                "content": 'password = "example-password-123"',
            }
        ],
        "existing_project": None,
    }

    result = SecurityGateway.inspect(
        json.dumps(payload)
    )

    assert result["allowed"] is False
    assert result["checks"]["code_security"] == "blocked"

    assert any(
        threat["rule"] == "hardcoded_secret"
        for threat in result["threats"]
    )
