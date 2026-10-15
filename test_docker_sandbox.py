import asyncio
from app.sandbox.docker_executor import DockerSandboxExecutor
from app.sandbox.policy import SandboxPolicy


async def main():
    policy = SandboxPolicy(timeout_seconds=10, max_output_bytes=4096,)
    executor = DockerSandboxExecutor(policy)

    result = await executor.execute("sandbox_test")

    print("Success:", result.success)
    print("Exit code:", result.exit_code)
    print("Timed out:", result.timed_out)
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)


if __name__ == "__main__":
    asyncio.run(main())
