
from dataclasses import dataclass


@dataclass(frozen=True)
class SandboxPolicy:
    """Security limits for executing generated code."""

    timeout_seconds: int = 10
    memory_limit_mb: int = 256
    cpu_limit_seconds: int = 5

    allow_network: bool = False
    allow_filesystem_write: bool = False

    max_output_bytes: int = 100_000
    max_processes: int = 10

    def __post_init__(self):
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than 0")

        if self.memory_limit_mb <= 0:
            raise ValueError("memory_limit_mb must be greater than 0")

        if self.cpu_limit_seconds <= 0:
            raise ValueError("cpu_limit_seconds must be greater than 0")

        if self.max_output_bytes <= 0:
            raise ValueError("max_output_bytes must be greater than 0")

        if self.max_processes <= 0:
            raise ValueError("max_processes must be greater than 0")
