"""
Day 2, step 2: pick ~35 clear, varied incident tickets from the public dataset.

How it works:
  1. Keep English "Incident" tickets from IT-related queues.
  2. Drop tickets that are too short (vague) or too long (rambling).
  3. Guess a category for each ticket with simple keywords. This guess is ONLY
     used to get variety; you set the real labels yourself on Day 5.
  4. Take 7 tickets per category (5 categories x 7 = 35), mixing priorities.
  5. Save them to data/tickets/public_tickets.json

Run:  python scripts/day2_pick_tickets.py

To swap out a ticket you don't like, add its "source_row" number to EXCLUDE
below and run the script again; it picks a replacement automatically.
"""

import json
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/tickets_20k.csv")
OUT = Path("data/tickets/public_tickets.json")
PER_CATEGORY = 7
SEED = 42  # fixed random seed, so you get the same picks every run
EXCLUDE: set[int] = {17151, 4121, 17862, 11808, 6519, 8724, 8842, 5962, 5074, 5453}

IT_QUEUES = {"Technical Support", "IT Support", "Service Outages and Maintenance", "Product Support"}

# Business complaints that aren't IT incidents (this dataset has many of them).
OFF_TOPIC = ["investment", "campaign", "marketing", "engagement", "forecast", "prognos"]

# The dataset repeats some stories hundreds of times; keep at most 2 of each theme.
REPEATED_THEMES = {
    "breach": ["breach", "unauthori", "data leak"],
    "encryption": ["encrypt"],
    "sync": ["synchroni", "syncing"],
}
MAX_PER_THEME = 2

# Keyword hints per category. Order matters: the first match wins, so the
# more specific categories (access, database, network) come first.
KEYWORDS = {
    # Note: no "unauthorized"/"breach" here: those pull in security-breach
    # stories, not the login/permission problems we mean by "access".
    "access": ["login", "log in", "sign in", "password", "permission", "access denied",
               "authentication", "locked out", "account locked", "mfa", "2fa", "sso",
               "credentials"],
    "database": ["database", "sql", "query", "db ", "data sync", "records", "data loss",
                 "corrupt", "backup"],
    "network": ["network", "vpn", "dns", "connectivity", "latency", "firewall", "router",
                "wi-fi", "wifi", "bandwidth", "packet", "timeout", "connection"],
    "application": ["crash", "bug", "error", "freez", "not responding", "update", "install",
                    "software", "application", "app "],
}


def guess_category(text: str) -> str:
    text = text.lower()
    for category, words in KEYWORDS.items():
        if any(w in text for w in words):
            return category
    return "other"


STOPWORDS = {"a", "an", "the", "with", "of", "for", "in", "on", "to", "and", "issue", "issues",
              "problem", "problems", "support", "report", "request", "regarding", "concern"}


def key_words(subject: str) -> set[str]:
    """Meaningful words of a subject line, used to spot near-duplicate tickets."""
    words = "".join(c if c.isalnum() else " " for c in str(subject).lower()).split()
    return {w for w in words if w not in STOPWORDS}


def pick_varied(group: pd.DataFrame, n: int) -> pd.DataFrame:
    """Take n tickets, skipping any whose subject shares 2+ key words with one already taken."""
    taken, seen = [], []
    for idx, row in group.iterrows():
        words = key_words(row["subject"])
        if any(len(words & s) >= 2 for s in seen):
            continue
        taken.append(idx)
        seen.append(words)
        if len(taken) == n:
            break
    return group.loc[taken]


def main() -> None:
    df = pd.read_csv(RAW)
    df["source_row"] = df.index  # remember where each ticket came from
    # Shuffle ONCE, before any filtering: then excluding a ticket only
    # replaces that ticket instead of reshuffling the whole selection.
    df = df.sample(frac=1, random_state=SEED)

    df = df[(df["language"] == "en") & (df["type"] == "Incident") & df["queue"].isin(IT_QUEUES)]
    df = df[df["body"].str.len().between(200, 900)]  # not too vague, not too long
    df = df[~df["source_row"].isin(EXCLUDE)]
    df = df[df["subject"].fillna("").str.strip() != ""]  # need a subject line
    df = df.drop_duplicates(subset="subject")

    text = (df["subject"] + " " + df["body"]).str.lower()
    df = df[~text.str.contains("|".join(OFF_TOPIC))]
    for words in REPEATED_THEMES.values():
        in_theme = text.loc[df.index].str.contains("|".join(words))
        keep = in_theme[in_theme].index[:MAX_PER_THEME]
        df = df[~in_theme | df.index.isin(keep)]

    tag_cols = [c for c in df.columns if c.startswith("tag_")]
    df["tags"] = df[tag_cols].apply(lambda r: [t for t in r if isinstance(t, str)], axis=1)
    df["category_guess"] = (df["subject"].fillna("") + " " + df["body"]).map(guess_category)
    print("Candidates per guessed category:")
    print(df["category_guess"].value_counts().to_string(), "\n")

    picks = []
    for category, group in df.groupby("category_guess"):
        # Already shuffled; interleave priorities so each category gets a mix of high/medium/low.
        group = group.copy()
        group["rank"] = group.groupby("priority").cumcount()
        picks.append(pick_varied(group.sort_values("rank", kind="stable"), PER_CATEGORY))
    chosen = pd.concat(picks).sort_values(["category_guess", "priority"])

    tickets = []
    for i, (_, row) in enumerate(chosen.iterrows(), start=1):
        tickets.append({
            "id": f"PUB-{i:03d}",
            "source": "Tobi-Bueck/customer-support-tickets (CC BY-NC 4.0)",
            "source_row": int(row["source_row"]),
            "subject": row["subject"] if isinstance(row["subject"], str) else "",
            "body": row["body"],
            "queue": row["queue"],
            "dataset_priority": row["priority"],
            "tags": row["tags"],
            "category_guess": row["category_guess"],
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(tickets, indent=2, ensure_ascii=False))
    print(f"Saved {len(tickets)} tickets to {OUT}\n")
    print(chosen.groupby(["category_guess", "priority"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
