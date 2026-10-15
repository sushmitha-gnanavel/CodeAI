from app.sandbox.executor import SandboxExecutor
from app.sandbox.policy import SandboxPolicy
from app.sandbox.firecracker import FirecrackerSandbox


def test_default_sandbox_policy():
    policy = SandboxPolicy()

    assert policy.timeout_seconds == 10
    assert policy.memory_limit_mb == 256
    assert policy.cpu_limit_seconds == 5

    assert policy.allow_network is False
    assert policy.allow_filesystem_write is False

    assert policy.max_output_bytes == 100_000
    assert policy.max_processes == 10


def test_custom_sandbox_policy():
    policy = SandboxPolicy(
        timeout_seconds=20,
        memory_limit_mb=512,
        cpu_limit_seconds=10,
        allow_network=False,
        allow_filesystem_write=True,
        max_output_bytes=200_000,
        max_processes=5,
    )

    assert policy.timeout_seconds == 20
    assert policy.memory_limit_mb == 512
    assert policy.cpu_limit_seconds == 10
    assert policy.max_output_bytes == 200_000
    assert policy.max_processes == 5


def test_sandbox_executor_uses_default_policy():
    executor = SandboxExecutor()

    assert executor.policy.timeout_seconds == 10
    assert executor.policy.memory_limit_mb == 256
    assert executor.policy.allow_network is False


def test_sandbox_executor_uses_custom_policy():
    policy = SandboxPolicy(
        timeout_seconds=30,
        memory_limit_mb=512,
    )

    executor = SandboxExecutor(policy)

    assert executor.policy is policy


def test_sandbox_execution_is_not_implemented_yet():
    executor = SandboxExecutor()

    try:
        import asyncio

        asyncio.run(
            executor.execute("generated_project")
        )

        assert False, "Expected NotImplementedError"

    except NotImplementedError as exc:
        assert str(exc) == (
            "Sandbox execution backend is not implemented yet."
        )

def test_firecracker_sandbox_uses_default_policy():
    sandbox = FirecrackerSandbox()

    assert sandbox.policy.timeout_seconds == 10
    assert sandbox.policy.memory_limit_mb == 256
    assert sandbox.policy.cpu_limit_seconds == 5
    assert sandbox.policy.allow_network is False


def test_firecracker_sandbox_uses_custom_policy():
    policy = SandboxPolicy(
        timeout_seconds=20,
        memory_limit_mb=512,
        cpu_limit_seconds=10,
    )

    sandbox = FirecrackerSandbox(policy)

    assert sandbox.policy is policy


def test_firecracker_execution_is_not_implemented_yet():
    import asyncio

    sandbox = FirecrackerSandbox()

    try:
        asyncio.run(
            sandbox.execute("generated_project")
        )

        assert False, "Expected NotImplementedError"

    except NotImplementedError as exc:
        assert str(exc) == (
            "Firecracker sandbox backend is not implemented yet."
        )