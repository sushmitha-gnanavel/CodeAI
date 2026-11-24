
import io
import json
import urllib.request
import urllib.error
import zipfile

URL = "http://localhost:8002/api/v1/generate"

fields = {
    "prompt": (
        "Create a simple Python program in main.py that validates "
        "whether a username and password are present. Keep it simple."
    ),
    "need_user_story": "true",
    "user_story": (
        "As a user, I want to enter my username and password "
        "so that I can check whether both fields are provided."
    ),
    "execute": "false",
}

boundary = "----CodeAITestBoundary"
body = bytearray()

for name, value in fields.items():
    body.extend(f"--{boundary}\r\n".encode())
    body.extend(
        f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
    )
    body.extend(value.encode())
    body.extend(b"\r\n")

body.extend(f"--{boundary}--\r\n".encode())

request = urllib.request.Request(
    URL,
    data=bytes(body),
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    },
    method="POST",
)

try:
    with urllib.request.urlopen(request, timeout=300) as response:
        content_type = response.headers.get("Content-Type", "")
        data = response.read()

        print("HTTP status:", response.status)
        print("Content-Type:", content_type)
        print("Response size:", len(data), "bytes")

        if "application/zip" not in content_type:
            print(data.decode("utf-8", errors="replace"))
            raise SystemExit("Expected a ZIP response.")

        output_path = "user_story_test_output.zip"

        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()

            with open(output_path, "wb") as output_file:
                output_file.write(data)

            print("\nFiles in generated ZIP:")
            for name in names:
                print("-", name)

            report_name = next(
                (
                    name
                    for name in names
                    if name.endswith("codeai_user_story_report.json")
                ),
                None,
            )

            if report_name is None:
                print("\nFAIL: User-story report was not found.")
            else:
                report = json.loads(archive.read(report_name))

                print("\nUser-story report:")
                print(json.dumps(report, indent=2))

                assert report["execution_status"] == "not_executed"
                assert report["scenario_count"] >= 1

                print("\nPASS: Scenario report exists and is valid.")

        print("\nZIP saved to:", output_path)

except urllib.error.HTTPError as exc:
    print("HTTP error:", exc.code)
    print(exc.read().decode("utf-8", errors="replace"))
except Exception as exc:
    print("Request failed:", str(exc))
