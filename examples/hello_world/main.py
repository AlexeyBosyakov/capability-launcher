import json
import sys

if __name__ == '__main__':
    params = json.load(sys.stdin)["params"]
    name = params["name"]
    print(f"Hello {name}")