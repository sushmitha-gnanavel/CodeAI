
import subprocess
import sys
from pathlib import Path

TEST_DIR = Path(__file__).parent / "manual_api_tests"

API_TESTS = [
    "test_absolute_path_api.py",
    "test_dependency_security_api.py",
    "test_duplicate_zip_api.py",
    "test_execute_api.py",
    "test_existing_project_api.py",
    "test_generate_only.py",
    "test_large_zip_api.py",
    "test_malicious_zip_api.py",
    "test_prompt_injection_api.py",
    "test_security_api.py",
    "test_too_many_zip_api.py",
    "test_user_story_api.py",
]

def main():
    print("CodeAI Manual API Test Runner")
    print("=" * 40)

    # Check API availability
    import urllib.request

    health_url = "http://127.0.0.1:8002/health"

    try:
        with urllib.request.urlopen(health_url, timeout=5) as response:
            if response.status != 200:
                raise RuntimeError("API health check failed")
    except Exception as exc:
        print(f"API is unavailable: {exc}")
        print("Start the CodeAI API before running these tests.")
        return 1

    passed = []
    failed = []

    for test in API_TESTS:
        test_path = TEST_DIR / test

        print(f"\nRunning: {test}")

        if not test_path.exists():
            print("File not found.")
            failed.append(test)
            continue

        result = subprocess.run(
            [sys.executable, str(test_path)],
            cwd=Path(__file__).parent
        )

        if result.returncode == 0:
            passed.append(test)
            print(f"PASSED: {test}")
        else:
            failed.append(test)
            print(f"FAILED: {test}")

    print("\n" + "=" * 40)
    print("MANUAL API TEST SUMMARY")
    print(f"Passed: {len(passed)}")
    print(f"Failed: {len(failed)}")

    if failed:
        print("\nFailed tests:")
        for test in failed:
            print(f"- {test}")
        return 1

    print("\nAll manual API tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
