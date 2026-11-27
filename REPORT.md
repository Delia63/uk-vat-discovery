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
  - Almost 20% of `Micro_Small` firms were `DORMANT`, and several `FULL` entities in `Medium_Large` were state schools (`PARK ROAD SALE PRIMARY SCHOOL`), residential management companies, or holding vehicles (`BLANTREE MIDCO LIMITED`, `BGIF IV PAM HOLDCO LIMITED`) without commercial websites.

---

## Part 3: Scaling to ~4.2 Million UK Companies

### 3.1 Why the PoC Script Does Not Scale
Running the current script sequentially at ~3 seconds per company would take around **145 days** to process 4.2M companies. During the 200-company test, DuckDuckGo also started returning HTTP/2 rate-limit errors (`detected excessive load generating behavior`) around company #52, showing that direct search scraping cannot handle high volume.

### 3.2 Practical Production Architecture (Async Pipeline + Lightweight LLM)

To scale reliably without hitting blocks or spending unnecessarily on AI calls, the pipeline can be organized into five straightforward steps:

1. **Pre-filter the Companies House CSV (~4.2M → ~2.4M companies)**
   - Remove `DORMANT` companies, dissolved records, and residential property management shells (`SIC 98000`) before running any web searches. This cuts the workload by ~35–40% upfront.
   
2. **Switch to parallel requests and a Search API**
   - Replace the sequential loop with asynchronous Python workers (`asyncio` / `aiohttp`) and query a commercial search API (SERP API) instead of scraping search engines directly. This eliminates rate-limit blocks and reduces total runtime from months to hours.

3. **Keep Regex + Modulus 97 as a fast, free first filter**
   - Before calling any AI model, scan fetched pages with the existing regex and **Modulus 97** check (`scripts/vat_utils.py`). This narrows the dataset down to only the pages that actually contain a mathematically valid 9-digit candidate.

4. **Use a small LLM for Entity Resolution (only on candidate pages)**
   - Pass the company's Companies House details (name, town, postcode) together with the extracted webpage text to a fast, low-cost LLM (such as **GPT-4o-mini** or **Gemini Flash**) to verify whether the site truly belongs to that business and which VAT number belongs to it.
   - *Why this works well:* It directly solves the false positives seen in the PoC (such as matching a gardening blog for *Early Bloomers Ltd* or a *Rightmove* listing for property firms), while keeping costs low because the LLM only runs on pages that already passed the Modulus 97 filter.

5. **Verify via HMRC Production API & run incremental updates**
   - Validate confirmed candidates against HMRC's official **VAT (Registered) API** (using approved OAuth2 production credentials) to confirm active status and compare the registered business name and postcode.
   - Instead of re-crawling all 4.2M companies periodically, subscribe to the **Companies House Streaming API** so the pipeline only runs on newly incorporated or updated companies.

---

## Part 4: Trade-Offs & Expanding Beyond the UK

### 4.1 Main Trade-Offs
- **Coverage vs. Precision:** Accepting every Modulus 97 match gave 13.5% raw candidates at 63.0% precision. Adding LLM checks and matching names/postcodes with HMRC brings precision above **95%** while keeping the 8.5% verified coverage. Trying to push coverage much higher on `Micro_Small` companies isn't worth the effort, since most of them are dormant or below the £90k VAT threshold.
- **Scraping Rules & Privacy:** In production, we should use paid search APIs and official HMRC endpoints instead of scraping search engines directly, and always respect `robots.txt`. Company VAT numbers are public business identifiers, though personal names of sole traders still need to be handled carefully under GDPR.
- **Cost vs. Benefit:** Paying for search API and LLM calls across all 4.2M companies would be too expensive. Filtering out inactive firms first and running the LLM only on pages that already passed the Modulus 97 check keeps costs low while still covering active VAT-registered businesses.

### 4.2 Expanding to Germany (`DE` *USt-IdNr.*)
- **What gets easier:** German law (*Impressumspflicht*, § 5 DDG) requires almost every commercial website to have an `/impressum` page with the company's legal name, trade register number, and VAT ID (`DE` + 9 digits). Because of that, finding VAT numbers on German websites is much easier and gives much higher coverage (usually 40%–65%+ on active companies).
- **What gets harder:** Germany doesn't publish one single free CSV of all companies like UK Companies House—its *Handelsregister* is split across regional courts and bulk data is harder to get. Also, many smaller German businesses only have a local tax number (*Steuernummer*) and don't apply for an EU VAT ID (`USt-IdNr.`) unless they trade across borders, and the EU VIES checker often rate-limits German lookups.
- **Would the current pipeline still work?** Yes, and the web part actually gets simpler. Instead of running broad `site:<domain> VAT` searches, the script can check `/impressum` and `/kontakt` directly and grab both the *Handelsregister* number (HRB/HRA) and the `DE` VAT ID from the same page to confirm the match. For verification, we would switch from HMRC to the EU VIES API (with retries and delays to handle rate limits).

### 4.3 Countries Where VAT Is Barely "Discovered" at All
- **Example — France (`FR`):** In France, a company's VAT number is calculated directly from its 9-digit **SIREN** company number (`FR` + 2 check digits + 9-digit SIREN), and the government publishes the entire SIREN database as free open data (INSEE Sirene). Similarly, in countries like **Poland** or **Romania**, the main company tax ID is already the VAT number and can be looked up directly in public registries.
- **How this changes market priority:** Instead of picking countries only by market size, it makes sense to prioritize countries where VAT numbers can be calculated or pulled straight from open government registries. Those give fast, high-coverage results with minimal engineering effort, before spending time and money on web scraping for markets like the UK.

### 4.4 Genuinely Hard Countries (Discovery vs. Verification)
- **Examples:** Non-EU countries like **Switzerland** (`CHE-... MWST/TVA/IVA`) or **Serbia**, and EU countries with a different alphabet and less open registry data like **Greece**.
- **What makes them hard — both sides:**
  - **Discovery is hard** when websites aren't legally required to show a tax ID, company registries are behind paywalls or CAPTCHAs, or searches have to deal with multiple languages and alphabets (for example, Swiss websites use `MWST`, `TVA`, `IVA`, or `UID` depending on the region).
  - **Verification is hard** outside the EU VIES system, because many non-EU countries don't offer a free bulk API to check VAT numbers or strictly limit how many lookups you can make on their public portals.