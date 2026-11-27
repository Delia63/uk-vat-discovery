import pandas as pd

csv_file = "data/results_200.csv"
df = pd.read_csv(csv_file)

candidates = df[df["PrimaryVAT"].notna() & (df["PrimaryVAT"].astype(str) != "")]
print(f"Total companies with candidate VAT to verify: {len(candidates)}")
print("Open in browser: https://www.gov.uk/check-uk-vat-number")
print("Type: tp = valid code & matching company | fp = valid code but wrong company | inv = invalid code\n")

for idx, row in candidates.iterrows():
    current_status = str(row["HMRC_Manual_Status"]).strip()
    if current_status in ["tp", "fp", "inv"]:
        continue

    vat_clean = str(row["PrimaryVAT"]).replace(".0", "").zfill(9)
    print("-" * 60)
    print(f"Companies House Entity : {row['CompanyName']} [{row['SampleStratum']}]")
    print(f"Website Found          : {row['WebsiteFound']}")
    print(f"All Candidates         : {row['CandidateVATs']}")
    print(f"VAT to Verify          : {vat_clean}  (EORI valid: {row['EORI_Valid']})")

    ans = input("HMRC Result (tp / fp / inv / skip): ").strip().lower()
    if ans in ["tp", "fp", "inv"]:
        df.at[idx, "HMRC_Manual_Status"] = ans
        df.to_csv(csv_file, index=False)

print("\n=== FINAL HMRC VALIDATED RESULTS ===")
for s in ["Micro_Small", "Medium_Large"]:
    sub = df[df["SampleStratum"] == s]
    tp = (sub["HMRC_Manual_Status"] == "tp").sum()
    fp = (sub["HMRC_Manual_Status"] == "fp").sum()
    inv = (sub["HMRC_Manual_Status"] == "inv").sum()
    print(f"{s}: True Positives = {tp} | False Positives = {fp} | Invalid = {inv}")