"""Print the SS58 address stored in a coldkeypub.txt / hotkeypub file (public data only)."""
import json
import sys

d = json.load(open(sys.argv[1]))
print(d.get("ss58Address") or d.get("ss58") or d["accountId"])
