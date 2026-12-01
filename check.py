#!/usr/bin/env python3
"""Read-only Solana watcher: POSTs new signatures for the receive wallet (and its USDC token accounts) to a webhook.
No keys, no spend. State = seen.txt (restored from actions/cache). First run only records a baseline."""
import json, os, sys, urllib.request
ADDR = "3KqLqnzBTo7NP88wajzkdymmVj2e8mUziBrLovBgjQ2v"
MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
RPC = os.environ.get("SOLANA_RPC", "https://api.mainnet-beta.solana.com")
STATE = "state/seen.txt"
def rpc(method, params):
    req = urllib.request.Request(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                 {"Content-Type": "application/json", "User-Agent": "usdc-watch/1.0"})
    d = json.load(urllib.request.urlopen(req, timeout=30))
    if "error" in d: raise RuntimeError("%s: %s" % (method, d["error"]))
    return d["result"]
def post(body):
    req = urllib.request.Request(os.environ["WEBHOOK_URL"], json.dumps(body).encode(),
          {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["WEBHOOK_SECRET"], "User-Agent": "usdc-watch/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r: print("webhook HTTP", r.status)
if "--test" in sys.argv:
    post({"event": "solana_inbound", "test": True, "address": ADDR, "signatures": []}); sys.exit(0)
targets = [ADDR] + [a["pubkey"] for a in rpc("getTokenAccountsByOwner", [ADDR, {"mint": MINT}, {"encoding": "jsonParsed"}])["value"]]
sigs = []
for t in targets:
    for s in rpc("getSignaturesForAddress", [t, {"limit": 25, "commitment": "confirmed"}]):
        if s.get("err") is None and s["signature"] not in sigs: sigs.append(s["signature"])
os.makedirs("state", exist_ok=True)
first = not os.path.exists(STATE)
seen = set() if first else set(open(STATE).read().split())
new = [s for s in sigs if s not in seen]
open(STATE, "w").write("\n".join(sorted(seen | set(sigs))) + "\n")
print("targets=%d sigs=%d new=%d baseline=%s" % (len(targets), len(sigs), len(new), first))
if new and not first:
    post({"event": "solana_inbound", "test": False, "address": ADDR, "signatures": new})
