# UK VAT Identifier Discovery — Technical Report

## Overview

Companies House (~4.2M+ active UK companies) and HM Revenue & Customs (HMRC) maintain separate registries, and there is no public bulk dataset linking Company Registration Numbers (CRN) to VAT Registration Numbers (VRN). Additionally, UK businesses are only required to register for VAT once their taxable turnover exceeds **£90,000**, so many micro-entities and dormant companies do not have a VAT number at all.

To test how well we can discover and verify UK VAT numbers automatically, I built a Proof of Concept (PoC) on a stratified sample of **200 active companies** (`100 Micro_Small` and `100 Medium_Large`).

**Main takeaways:**
- Secondary open datasets (procurement portals and EORI endpoints) are not enough on their own to find VAT numbers at scale.
- Searching company websites (`site:<domain> VAT` + legal pages), filtering with the **Modulus 97** checksum, and verifying results against HMRC achieved **13.0% verified coverage (72.2% precision)** on `Medium_Large` firms and **4.0% coverage (44.4% precision)** on `Micro_Small` firms (**8.5% overall**).
- Checking the company name returned by HMRC is essential: mathematical validation alone lets deregistered VAT numbers through, and generic company names often match unrelated blogs or property portals.

---

## Part 1: Research & Prototyping

### 1.1 Data Sources Tested

Before building the full 200-company pipeline, I tested several potential sources (`scripts/research_sources.py`):

- **Company Websites (Selected as Primary Source):** Companies often list their VAT number in the footer, *Terms & Conditions*, or *Privacy Policy*. Using `site:<domain> VAT` queries in a search engine also surfaces indexed text from deep pages even when direct HTTP requests are blocked.
- **HMRC Public VAT Checker (`gov.uk/check-uk-vat-number`) (Selected for Verification):** Free web tool that confirms whether a 9-digit VRN is active and displays the **registered business name and address**. Its main limitations are that you cannot search by company name and it is meant for manual lookups rather than bulk queries.
- **HMRC Open EORI API (`customs/eori/lookup`) (Auxiliary Check):** Public endpoint that checks `GB + 9-digit VAT + 000` without authentication. However, it only returns `valid: true/false` (no company name) and only covers companies that trade internationally. In our test, 8 out of 17 confirmed UK VAT companies had `EORI_Valid = False`.
- **HMRC VAT Registered API — Sandbox (Deferred to Production):** The sandbox environment only accepts synthetic test numbers from HMRC's documentation and returns `HTTP 404` for real VAT numbers (such as John Lewis `232457280`). Production access requires formal B2B approval.
- **UK Contracts Finder (Rejected):** Tested on 40 companies from our sample and got **0/40 matches**. The portal is heavily skewed toward large government contractors and rarely includes regular SMEs.
- **UK Business Aggregators (Excluded):** Sites like Endole, CompanyCheck, Pomanda, and 192.com rank high in search results for company names, but they only mirror Companies House fields and do not have VAT numbers.

### 1.2 Problems Encountered During the Website Pilot (`scripts/pilot_websites.py`)

I ran four small tests (10–15 companies each) to fix issues before running the full 200-company script:

1. **Attempt 1 — Direct HTML search with exact quotes (`"COMPANY LIMITED" TOWN UK`):**
   - *Result:* **0/15 sites found.** DuckDuckGo's HTML endpoint blocked direct `requests.post` calls with empty `HTTP 202` responses, and quoting `LIMITED` excluded commercial sites that use a shorter trading name.
   - *Fix:* Switched to the `ddgs` Python library and stripped `LIMITED`, `LTD`, `LLP`, `PLC`, and the town name from the search query.

2. **Attempt 2 — Basic `ddgs` search + strict regex (max 15 characters after `VAT`):**
   - *Result:* **8/15 URLs, 0/15 VATs.** Most links were UK business directories (`corpium.co.uk`, `192.com`, `ukcompanydir.com`), and labels like `"VAT Registration Number: 123 456 789"` exceeded the 15-character gap.
   - *Fix:* Built a blocklist of 30+ directory domains and increased the regex window to 35 characters (also supporting `V.A.T.` and spaces/dashes between digits).

3. **Attempt 3 — Crawling up to 8 internal links (`about`, `contact`, `terms`, `privacy`):**
   - *Result:* **10/10 URLs, 0/10 VATs.** Top navigation links (`About Us`, `Contact Sales`) filled the 8-page limit before the script ever reached the footer legal pages. Some sites also returned `HTTP 403` because of an incomplete `User-Agent` header.
   - *Fix:* Added a full desktop Chrome `User-Agent`, included the root homepage explicitly, and restricted internal crawling to legal keywords (`term`, `privacy`, `legal`, `statutory`, `imprint`).

4. **Attempt 4 — Adding `site:<domain> VAT` search snippets:**
   - *Result:* **8/10 sites and first confirmed match (`196370968` for *Alastair Sawday Publishing Co. Ltd*).** Searching `site:<domain> VAT` pulled VAT numbers straight from search snippets, bypassing `403` blocks on several sites.

---

## Part 2: Proof of Concept (200-Company Sample)

### 2.1 Sample & Pipeline Setup

Using `data/sample_200.csv`, I tested 200 active companies split evenly into two groups:
- **`Micro_Small` (100):** 79 `MICRO ENTITY`, 19 `DORMANT`, and 2 `SMALL`.
- **`Medium_Large` (100):** 94 `TOTAL EXEMPTION FULL`, 5 `FULL`, and 1 `GROUP`.

**How `scripts/run_poc_200.py` works:**
1. Searches `<CLEAN_COMPANY_NAME> UK` via `ddgs` and picks the first URL not on the directory blocklist.
2. Runs `site:<domain> VAT` to scan search snippets, then fetches the homepage and up to 6 internal legal pages.
3. Extracts 9-digit numbers near `VAT` or `GB` and validates them with HMRC's **Modulus 97** formula (`scripts/vat_utils.py`), checking both pre-2010 (`total % 97 == 0`) and post-2010 (`(total + 55) % 97 == 0`) rules.
4. Queries the HMRC Open EORI API (`GB + VAT + 000`) and saves progress row by row to `data/results_200.csv`.
5. Finally, all 27 candidate numbers were checked manually on `gov.uk/check-uk-vat-number` (`scripts/verify_candidates.py`) to compare the registered HMRC business name against Companies House.

### 2.2 Results

- **`Micro_Small` (100 companies tested):**
  - Websites found: **89** (89.0%)
  - Mod-97 candidates extracted: **9**
  - HMRC verification: **4 True Positives**, **3 False Positives**, **2 Invalid/Deregistered**
  - **Verified Coverage:** **4.0%** | **Precision:** **44.4%** (57.1% excluding deregistered numbers)

- **`Medium_Large` (100 companies tested):**
  - Websites found: **91** (91.0%)
  - Mod-97 candidates extracted: **18**
  - HMRC verification: **13 True Positives**, **5 False Positives**, **0 Invalid**
  - **Verified Coverage:** **13.0%** | **Precision:** **72.2%**

- **Overall Total (200 companies tested):**
  - Websites found: **180** (90.0%)
  - Mod-97 candidates extracted: **27**
  - HMRC verification: **17 True Positives**, **8 False Positives**, **2 Invalid/Deregistered**
  - **Verified Coverage:** **8.5%** | **Precision:** **63.0%** (68.0% excluding deregistered numbers)

### 2.3 What Went Wrong & Edge Cases Found

- **Wrong website matched by generic names (`fp`):**
  - `EARLY BLOOMERS LTD` matched a gardening blog post (`horticulture.co.uk/blogs/...`) and extracted `346314608` (which belongs to `TKO DIGITAL LTD`).
  - `AID HIRE LTD` matched `mobilityhire.com` (due to the phrase *"mobility aid hire"*), extracting `928220238` (`HORIZON MOBILITY LTD`).
  - `C.MACPHAIL LTD` matched the whisky retailer `gordonandmacphail.com` (`266070562`).

- **Property portals polluting results (`fp`):**
  - Both `NORTHOLME PROPERTIES LIMITED` and `PROPERTY DOT LTD` matched listings on `rightmove.co.uk`, pulling the exact same two VAT numbers (`100838839;918501823`). Adding property/marketplace portals to the blocklist and checking whether the domain name resembles the company name prevents this.

- **Deregistered numbers passing Modulus 97 (`inv`):**
  - Two numbers (`299563143` and `288986217`) passed the Modulus 97 math check—and `299563143` even returned `EORI_Valid = True`—but HMRC's checker showed both as invalid/cancelled. A checksum alone cannot prove a VAT number is still active.

- **Minor name differences between registries (`tp`):**
  - `BUILT ENVIRONMENT AND ARCHITECTURE MEDIA LIMITED` is registered at HMRC under the shorter name `BUILT ENVIRONMENT MEDIA LTD` (`811309859`).
  - `ALASTAIR SAWDAY PUBLISHING CO. LTD` appears at HMRC as `ALASTAIR SAWDAY PUBLISHING COMPANY LTD` (`196370968`).
  - Exact string matching would miss these; fuzzy token matching plus postcode comparison is needed.

- **Companies that don't trade online:**
  - Almost 20% of `Micro_Small` firms were `DORMANT`, and several `FULL` entities in `Medium_Large` were state schools (`PARK ROAD SALE PRIMARY SCHOOL`), residential management companies, or holding vehicles (`BLANTREE MIDCO LIMITED`, `BGIF IV PAM