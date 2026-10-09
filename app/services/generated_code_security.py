from typing import Any
from app.security.code_security import CodeSecurityScanner
from app.security.secret_scanner import SecretScanner
class GeneratedCodeSecurity:
    """
    Performs security scanning on AI-generated code.

    This includes:
    - baseline code security scanning
    - secret scanning

    It does not execute generated code.
    """
    @classmethod
    def scan(
        cls,
        code_blocks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Scan all extracted generated code blocks.
        Returns:
        {
            "allowed": bool,
            "threats": [...],
            "blocks_scanned": int
        }
        """
        if not isinstance(code_blocks, list):
            raise ValueError(
                "Generated code blocks must be a list"
            )
        threats: list[dict[str, Any]] = []
        for block in code_blocks:
            if not isinstance(block, dict):
                continue
            code = block.get("code")
            if not isinstance(code, str):
                continue
            # ---------------------------------------------
            # Baseline code security
            # ---------------------------------------------
            block_threats = CodeSecurityScanner.scan(
                code
            )
            for threat in block_threats:
                threat_with_context = {
                    **threat,
                    "filename": block.get("filename"),
                    "language": block.get("language"),
                }
                threats.append(
                    threat_with_context
                )
            # ---------------------------------------------
            # Stage 6 - Secret Scanning
            # ---------------------------------------------
            secret_findings = SecretScanner.scan(
                code
            )
            for finding in secret_findings:
                finding_with_context = {
                    **finding,
                    "filename": block.get("filename"),
                    "language": block.get("language"),
                }
                threats.append(
                    finding_with_context
                )
        return {
            "allowed": len(threats) == 0,
            "threats": threats,
            "blocks_scanned": len(code_blocks),
        }