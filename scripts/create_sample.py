import pandas as pd

input_csv = "data/BasicCompanyDataAsOneFile-2026-11-01.csv"
output_sample = "data/sample_200.csv"

cols = ["CompanyName", 
        "CompanyNumber", 
        "CompanyStatus", 
        "CompanyCategory", 
        "RegAddress.PostTown",
        "RegAddress.PostCode", 
        "Accounts.AccountCategory", 
        "SICCode.SicText_1", 
        "IncorporationDate",]

print("Se incarca fisierul csv")

df = pd.read_csv(input_csv, usecols=lambda c: c.strip() in cols, low_memory=False)
df.columns = df.columns.str.strip()

df = df[df["CompanyStatus"] == "Active"]
df = df[df["RegAddress.PostCode"].notna()]

micro_list = ["MICRO ENTITY", "SMALL", "DORMANT"]
large_list = ["FULL", "TOTAL EXEMPTION FULL", "MEDIUM", "GROUP"]

df_micro = df[df["Accounts.AccountCategory"].isin(micro_list)]
df_large = df[df["Accounts.AccountCategory"].isin(large_list)]

sample_micro = df_micro.sample(n=100, random_state=42).copy()
sample_micro["SampleStratum"] = "Micro_Small"

sample_large = df_large.sample(n=100, random_state=42).copy()
sample_large["SampleStratum"] = "Medium_Large"

final_sample = pd.concat([sample_micro, sample_large])
final_sample.to_csv(output_sample, index=False)

print("Esantion creat")
print(final_sample["SampleStratum"].value_counts())