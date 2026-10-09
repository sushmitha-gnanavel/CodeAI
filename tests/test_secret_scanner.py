from app.security.secret_scanner import SecretScanner


def test_private_key_is_detected():
    code = """
-----BEGIN RSA PRIVATE KEY-----
fake-private-key-data
-----END RSA PRIVATE KEY-----
"""

    findings = SecretScanner.scan(code)

    assert any(
        finding["rule"] == "private_key"
        for finding in findings
    )


def test_aws_access_key_is_detected():
    code = 'AWS_ACCESS_KEY_ID = "AKIA1234567890ABCDEF"'

    findings = SecretScanner.scan(code)

    assert any(
        finding["rule"] == "aws_access_key"
        for finding in findings
    )


def test_github_token_is_detected():
    code = 'TOKEN = "ghp_abcdefghijklmnopqrstuvwxyz123456"'

    findings = SecretScanner.scan(code)

    assert any(
        finding["rule"] == "github_token"
        for finding in findings
    )


def test_jwt_is_detected():
    code = (
        'token = '
        '"eyJabcdefghijklm.eyJnopqrstuvwxy.eyJzabcdefghijk"'
    )

    findings = SecretScanner.scan(code)

    assert any(
        finding["rule"] == "jwt_token"
        for finding in findings
    )


def test_bearer_token_is_detected():
    code = (
        'authorization = '
        '"Bearer abcdefghijklmnopqrstuvwxyz123456"'
    )

    findings = SecretScanner.scan(code)

    assert any(
        finding["rule"] == "bearer_token"
        for finding in findings
    )


def test_api_key_assignment_is_detected():
    code = 'API_KEY = "this-is-a-long-secret-api-key"'

    findings = SecretScanner.scan(code)

    assert any(
        finding["rule"] == "api_key_assignment"
        for finding in findings
    )


def test_database_credential_is_detected():
    code = (
        'DATABASE_URL = '
        '"postgresql://admin:secretpassword@localhost/mydb"'
    )

    findings = SecretScanner.scan(code)

    assert any(
        finding["rule"] == "database_credential"
        for finding in findings
    )


def test_normal_code_is_allowed():
    code = """
def add(a, b):
    return a + b
"""

    findings = SecretScanner.scan(code)

    assert findings == []


def test_empty_input_is_allowed():
    assert SecretScanner.scan("") == []
    assert SecretScanner.scan(None) == []


def test_findings_have_required_metadata():
    code = 'API_KEY = "this-is-a-long-secret-api-key"'

    findings = SecretScanner.scan(code)

    assert findings

    finding = findings[0]

    assert finding["type"] == "secret"
    assert finding["severity"] in {"high", "critical"}
    assert finding["confidence"] == "high"
    assert "rule" in finding