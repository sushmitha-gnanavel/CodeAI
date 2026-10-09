import urllib.request
import urllib.error
import uuid

url = "http://127.0.0.1:8001/api/v1/generate"
zip_file = "absolute_path_project.zip"

boundary = "----CodeAITest" + uuid.uuid4().hex
body = bytearray()


def add_field(name, value):
    body.extend((
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
        f"{value}\r\n"
    ).encode())


def add_file(field_name, filename, content):
    body.extend((
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
        "Content-Type: application/zip\r\n\r\n"
    ).encode())

    body.extend(content)
    body.extend(b"\r\n")


add_field(
    "prompt",
    "Modify the existing project and add a simple hello message."
)
add_field("language", "python")

with open(zip_file, "rb") as f:
    add_file("file", zip_file, f.read())

body.extend(f"--{boundary}--\r\n".encode())

request = urllib.request.Request(
    url,
    data=bytes(body),
    method="POST",
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}"
    },
)

try:
    with urllib.request.urlopen(request) as response:
        content = response.read()

        print("STATUS:", response.status)
        print("CONTENT-TYPE:", response.headers.get("Content-Type"))
        print("RESPONSE SIZE:", len(content))

except urllib.error.HTTPError as error:
    content = error.read()

    print("STATUS:", error.code)
    print("CONTENT-TYPE:", error.headers.get("Content-Type"))
    print("RESPONSE:", content.decode(errors="replace"))
