from pathlib import Path
import csv, random

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "synthetic"
OUT.mkdir(parents=True, exist_ok=True)
rng = random.Random(20261129)

accounts = []
for i in range(250):
    kind = "mule_scenario" if 10 <= i < 35 else ("small_business" if 35 <= i < 65 else "personal")
    accounts.append({
        "account_id": f"ACC_{i:04d}",
        "customer_id": f"CUST_{i:04d}",
        "country": "US",
        "business": kind,
        "initial_balance": round(rng.uniform(200, 12000), 2),
        "suspicious": "false",
        "isFraud": "false"
    })

transactions = []
tid = 1
# Background legitimate activity.
for _ in range(900):
    a, b = rng.sample(range(250), 2)
    transactions.append({
        "transaction_id": f"TX_{tid:06d}",
        "source_account": f"ACC_{a:04d}",
        "target_account": f"ACC_{b:04d}",
        "amount": round(rng.uniform(10, 900), 2),
        "transaction_type": rng.choice(["TRANSFER", "WIRE", "CREDIT", "PAYMENT"]),
        "timestamp": rng.randint(1, 720),
    })
    tid += 1
# Scenario rings: many incoming sources, followed by rapid outgoing transfers.
for mule in range(10, 35):
    senders = rng.sample([x for x in range(250) if x != mule], 9)
    receivers = rng.sample([x for x in range(250) if x != mule and x not in senders], 5)
    for sender in senders:
        transactions.append({
            "transaction_id": f"TX_{tid:06d}", "source_account": f"ACC_{sender:04d}",
            "target_account": f"ACC_{mule:04d}", "amount": round(rng.uniform(700, 2400), 2),
            "transaction_type": "TRANSFER", "timestamp": rng.randint(721, 800)
        }); tid += 1
    for receiver in receivers:
        transactions.append({
            "transaction_id": f"TX_{tid:06d}", "source_account": f"ACC_{mule:04d}",
            "target_account": f"ACC_{receiver:04d}", "amount": round(rng.uniform(800, 3000), 2),
            "transaction_type": "WIRE", "timestamp": rng.randint(801, 840)
        }); tid += 1

def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader(); writer.writerows(rows)

write_csv(OUT / "demo_accounts.csv", accounts)
write_csv(OUT / "demo_transactions.csv", transactions)
print(f"Generated {len(accounts)} accounts and {len(transactions)} transactions in {OUT}")
print("Synthetic scenario labels are not real AMLSim labels or real-world evidence.")
