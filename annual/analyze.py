"""Build a historical decision report with one-day-ahead holdout forecasts."""
import json
from pathlib import Path
import duckdb
import holidays
import numpy as np
import pandas as pd
import shapefile
from shapely.geometry import shape
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import mean_absolute_error

out = Path("public")
out.mkdir(exist_ok=True)
db = duckdb.connect("annual.duckdb", read_only=True)
d = db.sql("select * from daily order by service_date").df().set_index("service_date")
z = db.sql("select * from zones order by m,zone_id").df()
sources = db.sql("select distinct month(service_date) as m, source_hash from trips order by 1").df()
sources.to_csv(out/"sources.csv", index=False)
w = pd.read_csv("weather.csv.gz", header=None, usecols=[1,2,3,5], low_memory=False)
w = w[w[1].between(20240101,20241231) & w[2].isin(["PRCP","TMAX"]) & w[5].isna()]
w = w.pivot(index=1, columns=2, values=3)/10
w.index = pd.to_datetime(w.index.astype(str))
d["precip_mm"] = w.PRCP
d["max_c"] = w.TMAX
assert d.precip_mm.notna().sum() >= 360 and d.precip_mm.dropna().min() >= 0
calendar = holidays.US(years=2024, observed=True)
d["holiday"] = [calendar.get(day.date(), "") for day in d.index]
d["day_type"] = np.where(d.weekday > 5, "Weekend", "Weekday")


def features(y):
    x = pd.DataFrame(index=y.index)
    x["weekday"] = y.index.dayofweek
    x["holiday"] = [int(t.date() in calendar) for t in y.index]
    x["month"] = y.index.month
    for lag in [1, 7, 14, 21, 28]:
        x[f"lag{lag}"] = y.shift(lag)
    x["recent"] = y.shift(1).rolling(7).mean()
    return x


x = features(d.trips)
train = x.index.month < 11
valid = x.index.month == 11
test = x.index.month == 12
assert x.loc[test,"lag7"].equals(d.prior_week.loc[test].astype(float))
changed = d.trips.copy()
changed.loc[test] = 0
pd.testing.assert_frame_equal(features(changed).loc[:"2024-12-01"], x.loc[:"2024-12-01"])
model = ExtraTreesRegressor(n_estimators=180, min_samples_leaf=3, random_state=42)
use = train & x.notna().all(axis=1)
model.fit(x[use], d.trips[use])
validation = model.predict(x[valid])
score = lambda y, p: round(float(mean_absolute_error(y,p)), 2)
va = score(d.trips[valid], validation)
vb = score(d.trips[valid], x.lag7[valid])
model.fit(x[use|valid], d.trips[use|valid])
pred = model.predict(x[test]).round().astype(int)
d.loc[test,"forecast"] = pred
d.loc[test,"error"] = d.trips[test] - pred
mae = score(d.trips[test], pred)
baseline = score(d.trips[test], x.lag7[test])
history = pd.concat([d.trips.shift(7*i) for i in range(1,9)], axis=1)
median = history.median(axis=1)
mad = history.sub(median,axis=0).abs().median(axis=1)
d["typical"] = median.where(history.count(axis=1)==8)
d["deviation"] = ((d.trips-d.typical) / (1.4826*mad).clip(lower=1)).round(2)
d["flag"] = d.deviation.abs().ge(3.5)
stats = dict(validation_mae=va, validation_baseline=vb, december_mae=mae,
             december_baseline=baseline, selected_on_november="Extra Trees" if va<vb else "Prior week",
             trips=int(d.trips.sum()), charges=round(float(d.charges.sum()),2), flags=int(d.flag.sum()))
print("Annual metrics", stats, flush=True)
print(d.groupby(d.precip_mm.gt(0)).trips.agg(["mean","count"]))
print(d.groupby(d.holiday.ne("")).trips.agg(["mean","count"]))
print(d.nlargest(3,"trips")[["trips","holiday"]])
d.reset_index().to_csv(out/"daily.csv", index=False, date_format="%Y-%m-%d")
z.to_csv(out/"zones.csv", index=False)
reader = shapefile.Reader("zones.zip")
areas = {}
for item in reader.iterShapeRecords():
    rec = {k.lower():v for k,v in item.record.as_dict().items()}
    key = str(int(rec["locationid"]))
    geo = shape(item.shape.__geo_interface__).simplify(140, preserve_topology=True)
    entry = areas.setdefault(key,dict(name=rec["zone"], borough=rec["borough"], path=""))
    for poly in getattr(geo, "geoms", [geo]):
        for ring in [poly.exterior, *poly.interiors]:
            entry["path"] += "M" + " ".join(f"{round((a-900000)/200,1)},{round((300000-b)/200,1)}"
                                            for a,b in ring.coords) + "Z"
assert len(areas)>250
print("Map zones",len(areas),reader.bbox)
print("Top pickups",[(areas.get(str(i),{}).get("name"),int(n)) for i,n in z.groupby("zone_id").pickups.sum().nlargest(5).items()])
daily = json.loads(d.reset_index().to_json(orient="records", date_format="iso"))
for row in daily:
    row["service_date"] = row["service_date"][:10]
payload = dict(stats=stats, daily=daily, zones=json.loads(z.to_json(orient="records")), areas=areas)
(out/"data.json").write_text(json.dumps(payload,separators=(",",":"),allow_nan=False))
