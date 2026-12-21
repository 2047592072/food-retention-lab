"""Export only aggregate statistics for the GitHub Pages app."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "summary.json"
TABLES = ("audit", "segment", "validation", "sessions")


def export(database):
    from analysis_lab import run
    r = run(database)
    safe = {key: r[key].to_dict("records") for key in TABLES}
    safe["kpi"] = r["kpi"].to_dict()
    safe["cohorts"] = json.loads(r["cohorts"].reset_index().to_json(orient="records"))
    safe["ab"] = {key: float(r["ab"][key]) for key in ("diff","low","high","p","srm")}
    safe["ab"]["groups"] = r["ab"]["groups"].reset_index().to_dict("records")
    DATA.write_text(json.dumps(safe, ensure_ascii=False, allow_nan=False, indent=2)+"\n", encoding="utf8")


def read_snapshot():
    r = json.loads(DATA.read_text(encoding="utf8"))
    for key in TABLES:
        r[key] = pd.DataFrame(r[key])
    r["kpi"] = pd.Series(r["kpi"])
    r["cohorts"] = pd.DataFrame(r["cohorts"]).set_index(["首单月", "人数"])
    r["ab"]["groups"] = pd.DataFrame(r["ab"]["groups"]).set_index("variant")
    return r


if __name__ == "__main__":
    import sys
    export(sys.argv[1])
