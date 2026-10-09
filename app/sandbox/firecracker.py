from app.sandbox.executor import SandboxExecutor, SandboxResult
from app.sandbox.policy import SandboxPolicy


class FirecrackerSandbox(SandboxExecutor):
    """
    Firecracker-based sandbox backend.

    The actual Firecracker VM integration will be implemented
    when CodeAI is deployed on a supported Linux environment.
    """

    def __init__(
        self,
        policy: SandboxPolicy | None = None,
    ):
        super().__init__(policy)

    async def execute(
        self,
        project_path: str,
    ) -> SandboxResult:
        """
        Execute a project inside a Firecracker MicroVM.

        The real VM execution is intentionally not implemented
        in the Windows development environment yet.
        """

        raise NotImplementedError(
            "Firecracker sandbox backend is not implemented yet."
        )
