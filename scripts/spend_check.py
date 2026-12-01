"""Hourly spend audit: append the account's day-to-date spend to results/spend_log.jsonl and print the spend since the previous entry.
The account is shared with another user's traffic, so this is an upper bound on what the study spent."""
import json, pathlib, subprocess, time
ROOT = pathlib.Path(__file__).resolve().parents[1]; LOG = ROOT / "results" / "spend_log.jsonl"
u = json.loads(subprocess.run(["curl", "-s", "-m", "30", "-H", "Authorization: Bearer proxy-injected", "https://api.inferhub.dev/v1/me/usage"], capture_output=True, text=True).stdout)
row = dict(ts=time.time(), utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), day_since=u["window"]["since"], day_spend=float(u["window"]["spend_usdc"]), day_requests=u["window"]["requests"],
           all_time=float(u["all_time"]["spend_usdc"]), balance=float(u["balance"]["amount_usdc"]), balance_at=u["balance"]["updated_at"])
prev = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()] if LOG.exists() else []
with LOG.open("a") as f: f.write(json.dumps(row) + "\n")
if prev:
    p = prev[-1]; h = (row["ts"] - p["ts"]) / 3600
    d = max(row["all_time"] - p["all_time"], p["balance"] - row["balance"])      # the all-time counter lags; the balance drop is the live figure (deposits make it an underestimate)
    print(f"since {p['utc']}: ${d:.2f} in {h:.2f} h = ${d / max(h, 1e-9):.2f}/h (whole account); balance ${row['balance']:.2f} as of {row['balance_at']}")
else:
    print("first entry", row)
