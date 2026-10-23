import uuid
import urllib.request
import urllib.error
from pathlib import Path

url = "http://localhost:8002/api/v1/generate"
zip_path = Path("existing_project_input.zip")
output_path = Path("existing_project_modified.zip")

prompt = (
    "Modify the existing Python project so that it greets the user "
    "as Hello, CodeAI! instead of Hello, World!. Preserve the existing "
    "project structure and all unrelated files. Do not remove utils.py."
)

boundary = "----CodeAI" + uuid.uuid4().hex

body = (
    f"--{boundary}\r\n"
    'Content-Disposition: form-data; name="prompt"\r\n\r\n'
    f"{prompt}\r\n"
    f"--{boundary}\r\n"
    'Content-Disposition: form-data; name="file"; '
    f'filename="{zip_path.name}"\r\n'
    "Content-Type: application/zip\r\n\r\n"
).encode("utf-8")

body += zip_path.read_bytes()
body += f"\r\n--{boundary}--\r\n".encode("utf-8")

request = urllib.request.Request(
    url,
    data=body,
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}"
    },
    method="POST",
)

try:
    with urllib.request.urlopen(request, timeout=300) as response:
        data = response.read()
        print("HTTP status:", response.status)
        print("Content-Type:", response.headers.get("Content-Type"))

        if not data.startswith(b"PK"):
            print("Response is not a ZIP archive:")
            print(data[:2000].decode("utf-8", errors="replace"))
        else:
            output_path.write_bytes(data)
            print("Saved:", output_path)
            print("Bytes received:", len(data))

except urllib.error.HTTPError as error:
    print("HTTP error:", error.code)
    print(error.read().decode("utf-8", errors="replace"))
except Exception as error:
    print("Request failed:", repr(error))
