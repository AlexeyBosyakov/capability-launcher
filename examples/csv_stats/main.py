import base64
import io
import json
import os
import sys
from pathlib import Path
from urllib.parse import unquote

import pandas as pd


def decode_data_url(data_url: str) -> tuple[str, bytes]:
    header, _, payload = data_url.partition(",")
    name = next((unquote(p[5:]) for p in header.split(";") if p.startswith("name=")), "upload.csv")
    return name, base64.b64decode(payload) if header.endswith(";base64") else unquote(payload).encode()


params = json.load(sys.stdin)["params"]
name, content = decode_data_url(params["file"])
print(f"pandas {pd.__version__}, reading {name} ({len(content)} bytes)", file=sys.stderr)

frame = pd.read_csv(io.BytesIO(content))
if column := params.get("column"):
    if column not in frame.columns:
        sys.exit(f"column '{column}' not found; available: {', '.join(map(str, frame.columns))}")
    frame = frame[[column]]

stats = frame.describe(include="all").transpose()
stats.to_csv(Path(os.environ["LAUNCHER_OUTPUT_DIR"]) / "stats.csv")
print(json.dumps({"file": name, "rows": len(frame), "columns": list(map(str, frame.columns)),
                  "stats": json.loads(stats.to_json(orient="index"))}))
