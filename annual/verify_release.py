"""Validate embedded Power BI data and the public snapshot before publication."""
import base64
import csv
import io
import json
import os
from pathlib import Path
import re
from decimal import Decimal
from zipfile import ZipFile

public = Path("public")
with ZipFile("PowerBI.zip") as archive:
    def read(path):
        return json.loads(archive.read(path))

    report = read("Taxi.pbip")["artifacts"][0]["report"]["path"]
    model = read(report + "/definition.pbir")["datasetReference"]["byPath"]["path"]
    assert model == "../Taxi.SemanticModel"
    table = read("Taxi.SemanticModel/model.bim")["model"]["tables"][0]
    expr = "\n".join(table["partitions"][0]["source"]["expression"])
    payload = re.search(r'Binary.FromText\("([^"]+)"', expr).group(1)
    raw = base64.b64decode(payload, validate=True)
    assert raw == (public / "daily.csv").read_bytes()
    daily = list(csv.DictReader(io.StringIO(raw.decode())))
    assert len(daily) == 366
    count = sum(int(d["trips"]) for d in daily)
    charges = sum(Decimal(d["charges"]) for d in daily)
    assert count == 39712988 and charges == Decimal("1137627847.80")
    assert round(charges / count, 2) == Decimal("28.65")
    fields = {"Measure": {m["name"] for m in table["measures"]},
              "Column": {c["name"] for c in table["columns"]}}
    assert fields["Column"] <= daily[0].keys()
    visuals = [read(p) for p in archive.namelist() if p.endswith("/visual.json")]
    assert len(visuals) == 6
    used = set()
    for v in visuals:
        for slot in v["visual"]["query"]["queryState"].values():
            for projection in slot["projections"]:
                (kind, ref), = projection["field"].items()
                assert ref["Expression"]["SourceRef"]["Entity"] == table["name"]
                assert ref["Property"] in fields[kind]
                if kind == "Measure":
                    used.add(ref["Property"])
    assert used == fields["Measure"]
    print("Verified 6 visual bindings, 4 measures, 366 source records and card inputs")

files = {p:(public / p).read_text() for p in ["data.json","daily.csv","zones.csv","sources.csv"]}
for path,content in files.items():
    if path.endswith(".csv"):
        rows = list(csv.reader(io.StringIO(content)))
        assert all(len(r) == len(rows[0]) for r in rows)
        assert not any(cell.lstrip().startswith(("=", "+", "@")) for r in rows for cell in r)
    else:
        assert set(json.loads(content)) == {"stats","daily","zones","areas"}
        assert "<" not in content and ">" not in content
Path("snapshot.json").write_text(json.dumps({"run":int(os.getenv("GITHUB_RUN_ID",0)), "files":files}))
