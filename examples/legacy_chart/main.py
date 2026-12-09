import json
import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

params = json.load(sys.stdin)["params"]
function = params["function"]
points = params.get("points", 500)
runtime = f"Python {sys.version.split()[0]}, numpy {np.__version__}, matplotlib {matplotlib.__version__}"
print(runtime, file=sys.stderr)

x = np.linspace(-10, 10, points)
y = getattr(np, function)(x)

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(x, y)
ax.set_title(params.get("title", "Legacy chart"))
ax.grid(True)
fig.savefig(Path(os.environ["LAUNCHER_OUTPUT_DIR"]) / "chart.png", dpi=120, bbox_inches="tight")

print(json.dumps({"function": function, "points": points, "min": float(y.min()), "max": float(y.max()), "runtime": runtime}))
