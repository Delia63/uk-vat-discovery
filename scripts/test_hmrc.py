import requests
import os
from dotenv import load_dotenv

load_dotenv()

base_url = "https://test-api.service.hmrc.gov.uk"
client_id = os.getenv("HMRC_CLIENT_ID")
client_secret = os.getenv("HMRC_CLIENT_SECRET")

token_resp = requests.post(
    f"{base_url}/oauth/token",
    data={
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
    },
    timeout=10
)

token = token_resp.json()["access_token"]
print("Token obtinut")

vat_number = "553557881"
url = url = f"{base_url}/organisations/vat/check-vat-number/lookup/{vat_number}"
headers = {
    "Accept": "application/vnd.hmrc.2.0+json",
    "Authorization": f"Bearer {token}",
}

response = requests.get(url, headers=headers, timeout=10)
print(f"\nStatus HTTP: {response.status_code}")

if response.status_code == 200:
        target = response.json().get("target", {})
        print(f"Nume firma: {target.get('name')}")
        print(f"Adresa firma: {target.get('address')}")
else:
    print(f"Detalii: {response.text}")
