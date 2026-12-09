import json
import sys

params = json.load(sys.stdin)["params"]
text, operation = params["text"], params["operation"]
print(f"operation={operation}, {len(text)} characters", file=sys.stderr)

if operation == "word_count":
    stats = {"words": len(text.split()), "characters": len(text), "lines": len(text.splitlines())}
    print(json.dumps(stats))
else:
    print({"upper": text.upper(), "lower": text.lower(), "title": text.title(), "reverse": text[::-1]}[operation])
