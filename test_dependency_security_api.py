import urllib.request
import urllib.parse

url = "http://127.0.0.1:8001/api/v1/generate"

data = urllib.parse.urlencode({
    "prompt": "Create a Python requirements.txt file containing completely-made-up-package==1.0.0",
    "language": "python",
}).encode()

request = urllib.request.Request(
    url,
    data=data,
    method="POST",
)

try:
    with urllib.request.urlopen(request) as response:
        body = response.read()

        print("STATUS:", response.status)
        print("CONTENT-TYPE:", response.headers.get("Content-Type"))
        print("RESPONSE:", body.decode(errors="replace"))

except urllib.error.HTTPError as error:
    body = error.read()

    print("STATUS:", error.code)
    print("CONTENT-TYPE:", error.headers.get("Content-Type"))
    print("RESPONSE:", body.decode(errors="replace"))
