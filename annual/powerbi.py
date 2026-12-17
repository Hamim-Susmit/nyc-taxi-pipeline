"""Create a portable Power BI project with an embedded daily import."""
import base64
import json
from pathlib import Path
import requests
from jsonschema import validators
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7

root = Path("PowerBI")
model = "Taxi.SemanticModel"
report = "Taxi.Report"
base = "https://developer.microsoft.com/json-schemas/fabric/item/"
urls = {}


def document(filename, schema, **data):
    path = root / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    if schema:
        data["$schema"] = base.replace("/item/", "/pbip/") + schema + "/schema.json" if schema.startswith("pbip") else base + schema + "/schema.json"
        urls[path] = data
    path.write_text(json.dumps(data, indent=2))


document("Taxi.pbip", "pbipProperties/1.0.0", version="1.0",
         artifacts=[{"report":{"path": report}}], settings={"enableAutoRecovery":True})
document(model+"/definition.pbism", "semanticModel/definitionProperties/1.0.0", version="1.0", settings={})
document(report+"/definition.pbir", "report/definitionProperties/2.0.0", version="4.0",
         datasetReference={"byPath":{"path":"../"+model}})
blob = base64.b64encode(Path("public/daily.csv").read_bytes()).decode()
fields = {"service_date":"string","trips":"int64","charges":"double","day_type":"string",
          "forecast":"int64","prior_week":"int64","holiday":"string","precip_mm":"double"}
columns = [dict(name=k,dataType=v,sourceColumn=k) for k,v in fields.items()]
types = {"string":"type text","int64":"Int64.Type","double":"type number"}
casts = ",".join('{"'+k+'",'+types[v]+'}' for k,v in fields.items())
expr = ['let', ' Source = Csv.Document(Binary.FromText("'+blob+'", BinaryEncoding.Base64), [Delimiter=",",Encoding=65001,QuoteStyle=QuoteStyle.Csv]),',
        ' Named = Table.PromoteHeaders(Source),',
        ' Clean = Table.ReplaceValue(Named,"",null,Replacer.ReplaceValue,{"forecast","prior_week","precip_mm"}),',
        ' Typed = Table.TransformColumnTypes(Clean,{'+casts+'},"en-US")','in Typed']
measures = [dict(name=name, expression=exp, formatString=fmt) for name,exp,fmt in [
    ("Pickups","SUM(Daily[trips])","#,0"),("Passenger charges","SUM(Daily[charges])","$#,0"),
    ("Mean charge","DIVIDE([Passenger charges],[Pickups])","$0.00"),
    ("Daily average","AVERAGE(Daily[trips])","#,0")]]
document(model+"/model.bim", None, name="Taxi", compatibilityLevel=1567,
         model=dict(culture="en-US",tables=[dict(name="Daily",columns=columns,measures=measures,
            partitions=[dict(name="Daily",mode="import",source=dict(type="m",expression=expr))])]))
prefix = report+"/definition/"
page = "07b2fefe88317244ab45"
document(prefix+"report.json","report/definition/report/2.0.0",
         themeCollection={"baseTheme":{"name":"CY24SU06","reportVersionAtImport":"5.55","type":"SharedResources"}})
document(prefix+"pages/pages.json","report/definition/pagesMetadata/1.0.0",pageOrder=[page],activePageName=page)
folder = prefix+"pages/"+page+"/"
document(folder+"page.json","report/definition/page/1.4.0",name=page,displayName="Yellow taxi | 2024",width=1280,height=720,displayOption="FitToPage")


def projection(name,kind):
    return {"field":{kind:{"Expression":{"SourceRef":{"Entity":"Daily"}},"Property":name}},
            "queryRef":"Daily."+name}


def visual(i,kind,pos,measure,category=None):
    key = f"{i:020x}"
    state = {"Values" if kind=="card" else "Y":{"projections":[projection(measure,"Measure")]}}
    if category:
        state["Category"] = {"projections":[projection(category,"Column")]}
    x,y,width,height = pos
    document(folder+"visuals/"+key+"/visual.json","report/definition/visualContainer/2.1.0",
             name=key,position=dict(x=x,y=y,width=width,height=height,z=i,tabOrder=i),
             visual=dict(visualType=kind,query=dict(queryState=state)))


for i,m in enumerate(measures[:3]):
    visual(i+1,"card",(i*420+10,10,410,150),m["name"])
visual(4,"lineChart",(10,170,1260,310),"Pickups","service_date")
visual(5,"clusteredColumnChart",(10,490,620,220),"Daily average","day_type")
visual(6,"clusteredColumnChart",(640,490,630,220),"Mean charge","day_type")
import shutil
shutil.make_archive("PowerBI","zip",root)
from functools import lru_cache


@lru_cache(None)
def schema_at(uri):
    assert uri.startswith("https://developer.microsoft.com/")
    response = requests.get(uri, timeout=30)
    response.raise_for_status()
    return response.json()


registry = Registry(retrieve=lambda uri: Resource.from_contents(schema_at(uri), default_specification=DRAFT7))
for path, obj in urls.items():
    print("Checking", path, flush=True)
    schema = schema_at(obj["$schema"])
    validators.validator_for(schema)(schema,registry=registry).validate(obj)
