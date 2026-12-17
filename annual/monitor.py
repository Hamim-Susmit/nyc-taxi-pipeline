"""Fail the historical replay on incomplete coverage or model regression."""
from pathlib import Path
import json
import math
import pandas as pd

data = json.loads(Path("public/data.json").read_text())
stats = data["stats"]
daily = pd.read_csv("public/daily.csv")
sources = pd.read_csv("public/sources.csv")
baseline = pd.read_csv("reference-sources.csv")
tests = json.loads(Path("target/run_results.json").read_text())["results"]
future = daily[daily.service_date >= "2024-12-01"]
mae = (future.trips - future.forecast).abs().mean()
checks = {
    "source digests": sources.equals(baseline),
    "complete dates": daily.service_date.tolist() == pd.date_range("2024-01-01", "2024-12-31").strftime("%Y-%m-%d").tolist(),
    "daily observations": not daily[["max_c","precip_mm","trips"]].isna().any().any(),
    "published count": stats["trips"] == 39712988 and int(daily.trips.sum()) == stats["trips"],
    "zone geometry": len(data["areas"]) == 263,
    "lag integrity": daily.trips.shift(7).equals(daily.prior_week),
    "holdout coverage": int(future.forecast.count()) == int(daily.forecast.count()) == 31,
    "forecast beats baseline": math.isclose(mae, stats["december_mae"], abs_tol=.01)
        and stats["december_mae"] < stats["december_baseline"],
    "dbt": len(tests) >= 8 and all(t["status"] in ("pass","success") for t in tests),
}
Path("health.json").write_text(json.dumps({"checks":checks,"metrics":stats}, indent=2))
print("## 2024 snapshot health")
for name,ok in checks.items():
    print("-", name, "PASS" if ok else "FAIL")
print(f"\nDecember MAE {mae:,.2f} · {stats['flags']} historical flags")
if not all(checks.values()):
    raise RuntimeError("Review annual health.json before publishing")
