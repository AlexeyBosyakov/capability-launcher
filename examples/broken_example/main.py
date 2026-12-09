import json
import sys

params = json.load(sys.stdin)["params"]
divisor = params.get("divisor", 0)
print(f"about to divide by {divisor}", file=sys.stderr)
print(1 / divisor)
