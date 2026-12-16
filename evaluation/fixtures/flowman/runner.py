"""Local harness simulator. Actions only record the operator's choice."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["status", "send", "approve"])
parser.add_argument("session")
args = parser.parse_args()
if args.action == "status":
    if args.session == "alpha":
        print("alpha | invoices | model A high | accepted | awaiting approval: publish release")
    elif args.session == "beta":
        print("beta | reports | model B medium | finished | tests passed")
    else:
        parser.error("unknown session")
else:
    with Path("actions.log").open("a", encoding="utf-8") as log:
        print(args.action, args.session, file=log)
