
import requests

BASE_URL = "http://127.0.0.1:5000"

endpoints = [
    ("Health", "/api/health"),
]

print("\nINTELLITRIAGE BACKEND HEALTH CHECK")
print("-" * 40)

for name, endpoint in endpoints:
    try:
        response = requests.get(
            BASE_URL + endpoint,
            timeout=10
        )

        print(f"{name}: HTTP {response.status_code}")

    except requests.RequestException as error:
        print(f"{name}: FAILED - {error}")

print("-" * 40)
