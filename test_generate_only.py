
import urllib.request
import urllib.error
import zipfile
from pathlib import Path

url = "http://localhost:8002/api/v1/generate"

fields = {
    "prompt": (
        "Create a Python file named main.py containing "
        'only print("CodeAI generation only")'
    ),
    "execute": "false",
}

boundary = "----CodeAITestBoundary"
body = b""

for name, value in fields.items():
    body += f"--{boundary}\r\n".encode()
    body += (
        f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
    ).encode()
    body += value.encode() + b"\r\n"

body += f"--{boundary}--\r\n".encode()

request = urllib.request.Request(
    url,
    data=body,
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}"
    },
    method="POST",
)

try:
    with urllib.request.urlopen(request, timeout=180) as response:
        output = response.read()

    path = Path("codeai_generation_only.zip")
    path.write_bytes(output)

    with zipfile.ZipFile(path) as archive:
        files = archive.namelist()
        print("ZIP saved:", path)
        print("Contains main.py:", any(
            name.endswith("/main.py") for name in files
        ))
        print("Contains execution report:", any(
            name.endswith("/codeai_execution_result.json")
            for name in files
        ))

except urllib.error.HTTPError as exc:
    print("HTTP error:", exc.code)
    print(exc.read().decode(errors="replace"))
