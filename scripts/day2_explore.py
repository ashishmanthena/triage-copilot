"""
Day 2, step 1: look at the public ticket dataset before picking anything.

Dataset: "Customer Support Tickets" by Tobias Bueck (Softoft), CC BY-NC 4.0
https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets
(synthetic tickets, downloaded to data/raw/, which git ignores)

Run:  python scripts/day2_explore.py
"""

import pandas as pd

df = pd.read_csv("data/raw/tickets_20k.csv")
print(f"All tickets: {len(df):,} rows, columns: {list(df.columns)}\n")

# We only want English tickets that report something broken ("Incident").
en = df[(df["language"] == "en") & (df["type"] == "Incident")]
print(f"English incidents: {len(en):,}\n")

print("Which team (queue) they went to:")
print(en["queue"].value_counts().to_string(), "\n")

print("Priority the dataset gives them:")
print(en["priority"].value_counts().to_string(), "\n")

# Tags are spread over columns tag_1 ... tag_8; stack them into one list.
tags = en[[c for c in en.columns if c.startswith("tag_")]].stack()
print("Most common tags:")
print(tags.value_counts().head(15).to_string(), "\n")

# Read two real examples, so you get a feel for the writing.
for _, row in en[en["queue"] == "IT Support"].head(2).iterrows():
    print("=" * 70)
    print(f"[{row['priority']}] {row['subject']}")
    print(row["body"][:500])
