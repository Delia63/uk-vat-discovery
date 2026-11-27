import os
import time
from urllib.parse import urlparse, urljoin
import pandas as pd
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from vat_utils import find_vats_in_text

input_csv = "data/sample_200.csv"
output_csv = "data/results_200.csv"

df = pd.read_csv(input_csv)

done_numbers = set()
if os.path.exists(output_csv):
    existing_df = pd.read_csv(output_csv)
    done_numbers = set(existing_df["CompanyNumber"].astype(str))
    print(f"Found {len(done_numbers)} already processed companies. Resuming with the rest...")

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

ignored_sites = [
    "gov.uk", "endole.co.uk", "companycheck.co.uk", "checkcompany.co.uk",
    "opencorporates.com", "linkedin.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "yell.com", "dnb.com", "bloomberg.com", "wikipedia.org",
    "pomanda.com", "bizdb.co.uk", "companieslist.co.uk", "corpium.co.uk",
    "ukcompanydir.com", "rooplex.co.uk", "192.com", "gbrbusiness.com", "ebay.co.uk",
    "opengovuk.com", "privatefunddata.com", "scoriff.co.uk", "companypulse.co.uk",
    "companiesintheuk.co.uk", "ukdata.com", "dueDil.com", "creditsafe.com"
]

legal_words = ["term", "privacy", "legal", "statutory", "imprint"]
eori_url = "https://api.service.hmrc.gov.uk/customs/eori/lookup/check-multiple-eori"

ddgs = DDGS()

for index, row in df.iterrows():
    comp_num = str(row["CompanyNumber"]).strip()
    if comp_num in done_numbers:
        continue

    raw_name = str(row["CompanyName"]).strip()
    stratum = str(row["SampleStratum"]).strip()
    cat = str(row["Accounts.AccountCategory"]).strip()

    # Strip legal suffixes
    clean_name = raw_name
    for suffix in [" LIMITED", " LTD", " LLP", " PLC", " C.I.C."]:
        clean_name = clean_name.replace(suffix, "")
    clean_name = clean_name.strip()

    print(f"[{index + 1}/200] {raw_name} ({stratum})...")

    website = ""
    try:
        results = ddgs.text(f"{clean_name} UK", max_results=6)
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
    except Exception:
        pass

    found_vats = []
    source_method = "none"

    if website != "":
        parsed = urlparse(website)
        domain = parsed.netloc.replace("www.", "")
        base_site = f"{parsed.scheme}://{parsed.netloc}/"
        pages_to_scan = [base_site]

        try:
            time.sleep(1.2)
            vat_results = ddgs.text(f"site:{domain} VAT", max_results=5)
            for item in vat_results:
                snippet = item.get("title", "") + " " + item.get("body", "")
                for v in find_vats_in_text(snippet):
                    if v not in found_vats:
                        found_vats.append(v)
                        source_method = "search_snippet"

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

        for page in pages_to_scan:
            try:
                r_page = requests.get(page, headers=headers, timeout=8)
                if r_page.status_code == 200:
                    text = BeautifulSoup(r_page.text, "html.parser").get_text(" ")
                    for v in find_vats_in_text(text):
                        if v not in found_vats:
                            found_vats.append(v)
                            if source_method == "none":
                                source_method = "web_page"
            except Exception:
                pass

    eori_valid = "not_checked"
    if len(found_vats) > 0:
        print(f"   -> VAT found: {found_vats} ({source_method})")
        try:
            eori_code = f"GB{found_vats[0]}000"
            r_eori = requests.post(
                eori_url,
                json={"eoris": [eori_code]},
                headers={"Accept": "application/vnd.hmrc.1.0+json", "Content-Type": "application/json"},
                timeout=8,
            )
            if r_eori.status_code == 200:
                eori_valid = str(r_eori.json()[0].get("valid"))
        except Exception:
            eori_valid = "error"

    out_row = pd.DataFrame([{
        "CompanyNumber": comp_num,
        "CompanyName": raw_name,
        "SampleStratum": stratum,
        "AccountCategory": cat,
        "WebsiteFound": website,
        "CandidateVATs": ";".join(found_vats),
        "PrimaryVAT": found_vats[0] if len(found_vats) > 0 else "",
        "ExtractionMethod": source_method,
        "EORI_Valid": eori_valid,
        "HMRC_Manual_Status": ""  # Column populated after verification on gov.uk
    }])

    write_header = not os.path.exists(output_csv)
    out_row.to_csv(output_csv, mode="a", header=write_header, index=False)

    time.sleep(1.5)

print("\n=== RUN COMPLETE! ===")
res_df = pd.read_csv(output_csv)
for s in ["Micro_Small", "Medium_Large"]:
    sub = res_df[res_df["SampleStratum"] == s]
    sites = (sub["WebsiteFound"].notna() & (sub["WebsiteFound"] != "")).sum()
    vats = (sub["PrimaryVAT"].notna() & (sub["PrimaryVAT"] != "")).sum()
    print(f"{s}: Websites found = {sites}/100 | Candidate VATs found = {vats}/100")