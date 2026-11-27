# UK VAT Identifier Discovery

Proof of Concept (PoC) pipeline for discovering and verifying **HM Revenue & Customs (HMRC) VAT Registration Numbers** for UK companies listed in **Companies House**.

For full methodology, pilot iterations, error analysis, production scaling architecture, and the UK vs. Germany comparison, see **[REPORT.md](REPORT.md)**.

---

## Repository Structure

* **`data/`**
  * `sample_200.csv` — Stratified sample of 200 active UK companies (`100 Micro_Small`, `100 Medium_Large`).
  * `results_200.csv` — Full PoC output with extracted VAT candidates, EORI checks, and HMRC manual labels.
* **`scripts/`**
  * `vat_utils.py` — Regex extraction and HMRC Modulus 97 checksum validation (pre- and post-2010 rules).
  * `research_sources.py` — Part 1 evaluation of secondary open datasets (Contracts Finder, HMRC Open EORI API).
  * `pilot_websites.py` — Part 1 iterative prototype tested on a 10-company subset.
  * `run_poc_200.py` — Part 2 main discovery pipeline across all 200 companies (supports auto-resume).
  * `verify_candidates.py` — Interactive CLI helper for recording manual checks against `gov.uk`.
* **Root Files**
  * `REPORT.md` — Complete technical report (Parts 1–4).
  * `requirements.txt` — Python dependencies.
  * `README.md` — Project overview and setup instructions.

---

## Setup

Requires **Python 3.10+**. Install the required packages:

`pip install -r requirements.txt`

---

## Usage

All scripts should be run from the repository root directory (in the terminal):

1. **Evaluate secondary data sources (Part 1):**
   `python scripts/research_sources.py`

2. **Run the 10-company website pilot (Part 1):**
   `python scripts/pilot_websites.py`

3. **Run the 200-company PoC pipeline (Part 2):**
   `python scripts/run_poc_200.py`

   *Note: `data/results_200.csv` already stores the completed 200-company run and manual verification labels. Remove or rename `data/results_200.csv` if you want to re-run the pipeline from scratch.*

4. **Review or update HMRC verification labels:**
   `python scripts/verify_candidates.py`

---

## Summary of PoC Results

* **`Micro_Small` (100 companies):** 89 websites found, 9 Mod-97 candidates → **4 verified (`tp`)**, 3 false positives (`fp`), 2 deregistered (`inv`) — **4.0% verified coverage** | **44.4% precision**
* **`Medium_Large` (100 companies):** 91 websites found, 18 Mod-97 candidates → **13 verified (`tp`)**, 5 false positives (`fp`), 0 deregistered (`inv`) — **13.0% verified coverage** | **72.2% precision**
* **Total (200 companies):** 180 websites found (90%), 27 Mod-97 candidates → **17 verified (`tp`)**, 8 false positives (`fp`), 2 deregistered (`inv`) — **8.5% verified coverage** | **63.0% precision** (68.0% on active VATs)