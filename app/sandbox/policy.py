from dataclasses import dataclass


@dataclass(frozen=True)
class SandboxPolicy:
    """
    Defines security limits for executing generated code.
    """

    timeout_seconds: int = 10
    memory_limit_mb: int = 256
    cpu_limit_seconds: int = 5

    allow_network: bool = False
    allow_filesystem_write: bool = True

    max_output_bytes: int = 100_000
    max_processes: int = 10