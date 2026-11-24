
import json
import urllib.request
import zipfile
from pathlib import Path
from io import BytesIO

url = "http://localhost:8002/api/v1/generate"

boundary = "----CodeAITestBoundary"

fields = {
    "prompt": (
        "Create a Python file named main.py containing "
        'only print("Hello from CodeAI sandbox")'
    ),
    "execute": "true",
}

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
    url,
    data=bytes(body),
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}"
    },
    method="POST",
)

try:
    with urllib.request.urlopen(request, timeout=300) as response:
        zip_bytes = response.read()

except urllib.error.HTTPError as exc:
    print("HTTP status:", exc.code)
    print("API error response:")
    print(exc.read().decode("utf-8", errors="replace"))
    raise

output = Path("codeai_execution_test.zip")
output.write_bytes(zip_bytes)

with zipfile.ZipFile(BytesIO(zip_bytes)) as archive:
    result_files = [
        name for name in archive.namelist()
        if name.endswith("codeai_execution_result.json")
    ]

    if not result_files:
        raise RuntimeError("Execution result JSON was not found in ZIP.")

    result = json.loads(archive.read(result_files[0]))

    print("ZIP saved:", output)
    print(json.dumps(result, indent=2))
