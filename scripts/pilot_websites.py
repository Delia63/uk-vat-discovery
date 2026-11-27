import time
from urllib.parse import urlparse, urljoin
import pandas as pd
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from vat_utils import find_vats_in_text

df = pd.read_csv("data/sample_200.csv")

big_firms = df[df["Accounts.AccountCategory"].isin(["FULL", "GROUP"])]
other_firms = df[df["Accounts.AccountCategory"] == "TOTAL EXEMPTION FULL"].head(4)
pilot_df = pd.concat([big_firms, other_firms])

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

ignored_sites = [
    "gov.uk", "endole.co.uk", "companycheck.co.uk", "checkcompany.co.uk",
    "opencorporates.com", "linkedin.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "yell.com", "dnb.com", "bloomberg.com", "wikipedia.org",
    "pomanda.com", "bizdb.co.uk", "companieslist.co.uk", "corpium.co.uk",
    "ukcompanydir.com", "rooplex.co.uk", "192.com", "gbrbusiness.com", "ebay.co.uk",
    "opengovuk.com", "privatefunddata.com", "scoriff.co.uk"
]

legal_words = ["term", "privacy", "legal", "statutory", "imprint"]

ddgs = DDGS()
sites_found = 0
vats_found = 0

for index, row in pilot_df.iterrows():
    raw_name = str(row["CompanyName"]).strip()
    cat = str(row["Accounts.AccountCategory"]).strip()

    clean_name = raw_name.replace(" LIMITED", "").replace(" LTD", "").strip()
    query = f"{clean_name} UK"
    print(f"\nCompany: {raw_name} [{cat}]")

    # 1. Search for the company's official website
    website = None
    try:
        results = ddgs.text(query, max_results=6)
        for item in results:
            href = item.get("href", "")
            if href.startswith("http"):
                is_bad = False
                for bad in ignored_sites:
                    if bad in href.lower():
                        is_bad = True
                if not is_bad:
                    website = href
                    break
    except Exception as e:
        print("  Search error:", e)

    if website is None:
        print("  -> No official website found.")
        time.sleep(2)
        continue

    sites_found += 1
    parsed = urlparse(website)
    domain = parsed.netloc.replace("www.", "")
    base_site = f"{parsed.scheme}://{parsed.netloc}/"
    print(f"  -> Website found: {base_site}")

    found_vats = []
    pages_to_scan = [base_site]

    try:
        time.sleep(1.5)
        vat_results = ddgs.text(f"site:{domain} VAT", max_results=5)
        for item in vat_results:
            snippet = item.get("title", "") + " " + item.get("body", "")
            for v in find_vats_in_text(snippet):
                if v not in found_vats:
                    found_vats.append(v)

            link = item.get("href", "")
            if link.startswith("http") and link not in pages_to_scan:
                pages_to_scan.append(link)
    except Exception:
        pass

    try:
        r_home = requests.get(base_site, headers=headers, timeout=8)
        if r_home.status_code == 200:
            soup_home = BeautifulSoup(r_home.text, "html.parser")
            for a in soup_home.find_all("a", href=True):
                full_link = urljoin(base_site, a["href"])
                link_text = (a.get_text() + " " + a["href"]).lower()

                if urlparse(full_link).netloc == parsed.netloc and full_link not in pages_to_scan:
                    for word in legal_words:
                        if word in link_text:
                            pages_to_scan.append(full_link)
                            break

                if len(pages_to_scan) >= 7:
                    break
    except Exception:
        pass

    # 4. Scan collected pages
    for page in pages_to_scan:
        try:
            r_page = requests.get(page, headers=headers, timeout=8)
            if r_page.status_code == 200:
                text = BeautifulSoup(r_page.text, "html.parser").get_text(" ")
                for v in find_vats_in_text(text):
                    if v not in found_vats:
                        found_vats.append(v)
        except Exception:
            pass

    if len(found_vats) > 0:
        vats_found += 1
        print("  -> CANDIDATE VAT FOUND:", found_vats)
    else:
        print(f"  -> No VAT found (checked {len(pages_to_scan)} pages).")

    time.sleep(2)

print("\n=== PILOT SUMMARY (10 COMPANIES) ===")
print(f"Websites found      : {sites_found} / 10")
print(f"Candidate VATs found: {vats_found} / 10")