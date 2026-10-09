from dataclasses import dataclass
from typing import Optional

from app.sandbox.policy import SandboxPolicy


@dataclass
class SandboxResult:
    """
    Result returned after sandbox execution.
    """

    success: bool
    exit_code: Optional[int]
    stdout: str
    stderr: str
    timed_out: bool


class SandboxExecutor:
    """
    Abstract interface for executing generated projects
    inside an isolated environment.

    This class does not execute code yet.
    """

    def __init__(
        self,
        policy: SandboxPolicy | None = None,
    ):
        self.policy = policy or SandboxPolicy()

    async def execute(
        self,
        project_path: str,
    ) -> SandboxResult:
        """
        Execute a generated project inside a sandbox.

        The actual isolated runtime will be implemented later.
        """

        raise NotImplementedError(
            "Sandbox execution backend is not implemented yet."
        )
