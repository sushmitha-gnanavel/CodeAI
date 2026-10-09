import urllib.request

zip_data = open("existing_project_api_test.zip", "rb").read()

boundary = "----CodeAITestBoundary"

body = (
    f"--{boundary}\r\n"
    'Content-Disposition: form-data; name="prompt"\r\n'
    "\r\n"
    "Modify main.py so that it prints Modified by CodeAI. Do not modify utils.py.\r\n"
    f"--{boundary}\r\n"
    'Content-Disposition: form-data; name="file"; filename="existing_project_api_test.zip"\r\n'
    "Content-Type: application/zip\r\n"
    "\r\n"
).encode()

body += zip_data
body += f"\r\n--{boundary}--\r\n".encode()

request = urllib.request.Request(
    "http://127.0.0.1:8001/api/v1/generate",
    data=body,
    method="POST",
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}"
    },
)

response = urllib.request.urlopen(request)

print("STATUS:", response.status)
print("CONTENT-TYPE:", response.headers.get("Content-Type"))

with open("modified_project_api_test.zip", "wb") as f:
    f.write(response.read())

print("SAVED: modified_project_api_test.zip")
