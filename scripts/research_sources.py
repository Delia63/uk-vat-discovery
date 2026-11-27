import time
import pandas as pd
import requests
from vat_utils import find_vats_in_text

print("--- 1. SAMPLE ANALYSIS ---")
df = pd.read_csv("data/sample_200.csv")

print("Companies in Micro_Small:")
print(df[df["SampleStratum"] == "Micro_Small"]["Accounts.AccountCategory"].value_counts())

print("\nCompanies in Medium_Large:")
print(df[df["SampleStratum"] == "Medium_Large"]["Accounts.AccountCategory"].value_counts())

print("\n--- 2. CONTRACTS FINDER TEST (first 40 companies) ---")
cf_url = "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search"

test_df = pd.concat([
    df[df["SampleStratum"] == "Micro_Small"].head(20),
    df[df["SampleStratum"] == "Medium_Large"].head(20),
])

found_in_contracts = 0
found_vat_in_contracts = 0

for index, row in test_df.iterrows():
    name = str(row["CompanyName"])
    try:
        response = requests.get(cf_url, params={"keyword": name, "limit": 5}, timeout=10)
        if response.status_code == 200:
            releases = response.json().get("release", [])
            if len(releases) > 0:
                found_in_contracts += 1
                vats = find_vats_in_text(str(releases))
                if len(vats) > 0:
                    found_vat_in_contracts += 1
                    print(f"Found VAT for {name}: {vats}")
    except Exception:
        pass
    time.sleep(0.2)

print(f"Companies found in public procurement: {found_in_contracts} / 40")
print(f"Companies with VAT extracted from procurement: {found_vat_in_contracts} / 40")

print("\n--- 3. HMRC OPEN EORI API TEST ---")
eori_url = "https://api.service.hmrc.gov.uk/customs/eori/lookup/check-multiple-eori"
headers = {
    "Accept": "application/vnd.hmrc.1.0+json",
    "Content-Type": "application/json",
}

body = {
    "eoris": [
        "GB232457280000",
        "GB333289454000",
        "GB123456789000",
    ]
}

response = requests.post(eori_url, json=body, headers=headers, timeout=10)
print("EORI API Status:", response.status_code)
if response.status_code == 200:
    for item in response.json():
        print(item)