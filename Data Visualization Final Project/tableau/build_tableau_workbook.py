"""
Generate the System A starter workbook from the Gold CSVs.

    python tableau/build_tableau_workbook.py

Writes
  tableau/Chicago_VisionZero_System_A.twb    reads ../chicago_visionzero_final/data/ directly
  tableau/Chicago_VisionZero_System_A.twbx   packaged: the .twb plus the five Gold CSVs it uses

The XML was written without Tableau available, so open it in Tableau Desktop,
check every sheet, then use File → Save As → Packaged Workbook (.twbx) to let
Tableau write the final file. If a sheet fails to open, rebuild it with
tableau/TABLEAU_BUILD_GUIDE.md (same data sources, same layout).
"""
from __future__ import annotations

import uuid
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

import pandas as pd

HERE = Path(__file__).resolve().parent
GOLD = HERE.parent / "chicago_visionzero_final" / "data"
NAME = "Chicago_VisionZero_System_A"

SOURCES = {  # key: (csv, caption)
    "annual": ("gold_annual_citywide_trends.csv", "Annual citywide trends"),
    "corr": ("gold_corridor_capital_allocation.csv", "Corridor capital allocation"),
    "hourly": ("gold_hourly_vru_lighting_profile.csv", "Hourly profile"),
    "grid": ("gold_hotspot_grid.csv", "Hotspot grid"),
    "users": ("gold_road_user_ksi.csv", "Road user KSI"),
}
DIMENSIONS = {"Year", "Hour", "Corridor_Name", "Corridor_Type", "Recommended_Intervention", "Road_User_Class", "Cell_ID", "Road_User"}
GEO = {"Latitude": "[Geographical].[Latitude]", "Longitude": "[Geographical].[Longitude]"}


def uid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def tdtype(s: pd.Series, name: str) -> str:
    if name in ("Year", "Hour"):
        return "integer"
    if pd.api.types.is_integer_dtype(s):
        return "integer"
    if pd.api.types.is_float_dtype(s):
        return "real"
    return "string"


def datasource(key: str, directory: str) -> tuple[str, dict]:
    csv, caption = SOURCES[key]
    df = pd.read_csv(GOLD / csv, nrows=2000)
    cols, meta = [], {}
    for i, c in enumerate(df.columns):
        dt = tdtype(df[c], c)
        role = "dimension" if (c in DIMENSIONS or dt == "string") else "measure"
        typ = ("ordinal" if dt == "integer" else "nominal") if role == "dimension" else "quantitative"
        meta[c] = (dt, role, typ)
        cols.append(f"<column datatype='{dt}' name={quoteattr(c)} ordinal='{i}' />")
    table = "[" + csv.replace(".csv", "#csv") + "]"
    ds_cols = "".join(
        f"<column datatype='{dt}' name={quoteattr('[' + c + ']')} role='{role}' type='{typ}'"
        + (f" semantic-role='{GEO[c]}'" if c in GEO else "") + " />"
        for c, (dt, role, typ) in meta.items())
    xml = f"""
    <datasource caption={quoteattr(caption)} inline='true' name='federated.{key}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption={quoteattr(csv.replace('.csv', ''))} name='textscan.{key}'>
            <connection class='textscan' directory={quoteattr(directory)} filename={quoteattr(csv)} password='' server='' />
          </named-connection>
        </named-connections>
        <relation connection='textscan.{key}' name={quoteattr(csv)} table={quoteattr(table)} type='table'>
          <columns character-set='UTF-8' header='yes' locale='en_US' separator=','>{''.join(cols)}</columns>
        </relation>
      </connection>
      <aliases enabled='yes' />
      {ds_cols}
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
    </datasource>"""
    return xml, meta


def ci(key, meta, col, agg):
    """column-instance name + dependency XML"""
    dt, role, typ = meta[col]
    if agg == "none":
        suffix = "ok" if typ == "ordinal" else "nk"
        name, deriv, t = f"[none:{col}:{suffix}]", "None", typ
    else:
        name, deriv, t = f"[{agg}:{col}:qk]", agg.capitalize(), "quantitative"
    dep = f"<column-instance column={quoteattr('[' + col + ']')} derivation='{deriv}' name={quoteattr(name)} pivot='key' type='{t}' />"
    return f"[federated.{key}].{name}", dep, (col, dt, role, typ)


def worksheet(name, key, meta, rows, cols, mark, encodings=(), title=None):
    used, deps, cdefs, shelf = {}, [], {}, {"rows": [], "cols": []}
    for where, items in (("rows", rows), ("cols", cols)):
        for col, agg in items:
            ref, dep, c = ci(key, meta, col, agg)
            shelf[where].append(ref)
            deps.append(dep)
            cdefs[c[0]] = c
    enc = []
    for kind, col, agg in encodings:
        ref, dep, c = ci(key, meta, col, agg)
        deps.append(dep)
        cdefs[c[0]] = c
        enc.append(f"<{kind} column={quoteattr(ref)} />")
    cdef_xml = "".join(
        f"<column datatype='{dt}' name={quoteattr('[' + c + ']')} role='{role}' type='{typ}'"
        + (f" semantic-role='{GEO[c]}'" if c in GEO else "") + " />" for c, dt, role, typ in cdefs.values())
    ttl = (f"<layout-options><title><formatted-text><run bold='true' fontsize='13'>{title}</run></formatted-text></title></layout-options>"
           if title else "")
    return f"""
    <worksheet name={quoteattr(name)}>
      {ttl}
      <table>
        <view>
          <datasources><datasource caption={quoteattr(SOURCES[key][1])} name='federated.{key}' /></datasources>
          <datasource-dependencies datasource='federated.{key}'>{cdef_xml}{''.join(dict.fromkeys(deps))}</datasource-dependencies>
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view><breakdown value='auto' /></view>
            <mark class='{mark}' />
            {'<encodings>' + ''.join(enc) + '</encodings>' if enc else ''}
          </pane>
        </panes>
        <rows>{' / '.join(shelf['rows'])}</rows>
        <cols>{' / '.join(shelf['cols'])}</cols>
      </table>
      <simple-id uuid='{uid()}' />
    </worksheet>"""


def build(directory: str) -> str:
    ds_xml, metas = [], {}
    for k in SOURCES:
        x, m = datasource(k, directory)
        ds_xml.append(x)
        metas[k] = m
    sheets = [
        ("KSI Trend", worksheet("KSI Trend", "annual", metas["annual"], [("Severe_Injury_Crashes", "sum")], [("Year", "none")], "Line",
                                title="KSI crashes per year, 2018–2025")),
        ("Road User Risk", worksheet("Road User Risk", "users", metas["users"], [("Road_User", "none")], [("KSI_Rate_Pct", "sum")], "Bar",
                                     encodings=[("color", "Road_User", "none")], title="KSI rate per person involved (%)")),
        ("Corridor Severity", worksheet("Corridor Severity", "corr", metas["corr"], [("Corridor_Name", "none")],
                                        [("Severe_Injury_Crashes", "sum")], "Bar", encodings=[("color", "Darkness_Severe_Pct", "sum")],
                                        title="Severe crashes per year by corridor (entire street name)")),
        ("Hourly KSI", worksheet("Hourly KSI", "hourly", metas["hourly"], [("KSI_Crashes_Per_Year", "sum")], [("Hour", "none")], "Bar",
                                 encodings=[("color", "Dark_Share_Pct", "sum")], title="KSI crashes per year by hour (colour = share after dark)")),
        ("Hotspot Map", worksheet("Hotspot Map", "grid", metas["grid"], [("Latitude", "avg")], [("Longitude", "avg")], "Circle",
                                  encodings=[("lod", "Cell_ID", "none"), ("size", "KSI_Crashes", "sum"), ("color", "KSI_Crashes", "sum")],
                                  title="KSI crashes by ¼-mile cell")),
    ]
    zones, zid = [], 3
    layout = [("KSI Trend", 0, 9000, 33333, 45000), ("Road User Risk", 33333, 9000, 33333, 45000), ("Hourly KSI", 66666, 9000, 33334, 45000),
              ("Corridor Severity", 0, 54000, 50000, 46000), ("Hotspot Map", 50000, 54000, 50000, 46000)]
    for n, x, y, w, h in layout:
        zones.append(f"<zone h='{h}' id='{zid}' name={quoteattr(n)} w='{w}' x='{x}' y='{y}' />")
        zid += 1
    dash = f"""
    <dashboard name='System A · Macro Monitor'>
      <style />
      <size maxheight='900' maxwidth='1440' minheight='900' minwidth='1440' />
      <zones>
        <zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
          <zone h='9000' id='2' type-v2='text' w='100000' x='0' y='0'>
            <formatted-text><run bold='true' fontsize='20'>Chicago Vision Zero · System A Macro Monitor</run><run fontsize='12'>   Gold layer 2018–2025 · Crashes + Vehicles + People</run></formatted-text>
          </zone>
          {''.join(zones)}
        </zone>
      </zones>
      <simple-id uuid='{uid()}' />
    </dashboard>"""
    windows = "".join(f"<window class='worksheet' name={quoteattr(n)}><simple-id uuid='{uid()}' /></window>" for n, _ in sheets)
    windows += f"<window class='dashboard' maximized='true' name='System A · Macro Monitor'><viewpoints /><active id='-1' /><simple-id uuid='{uid()}' /></window>"
    return f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='18.1' source-build='2023.3.0 (20233.23.0911.1415)' source-platform='mac' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest><SheetIdentifierTracking /><WindowsPersistSimpleIdentifiers /></document-format-change-manifest>
  <preferences><preference name='ui.encoding.shelf.height' value='24' /><preference name='ui.shelf.height' value='26' /></preferences>
  <datasources>{''.join(ds_xml)}
  </datasources>
  <worksheets>{''.join(x for _, x in sheets)}
  </worksheets>
  <dashboards>{dash}
  </dashboards>
  <windows source-height='30'>{windows}</windows>
</workbook>
"""


def main():
    from lxml import etree
    twb = build("../chicago_visionzero_final/data")
    etree.fromstring(twb.encode())                      # well-formed check
    (HERE / f"{NAME}.twb").write_text(twb, encoding="utf-8")
    packaged = build("Data/gold")
    with zipfile.ZipFile(HERE / f"{NAME}.twbx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{NAME}.twb", packaged)
        for csv, _ in SOURCES.values():
            z.write(GOLD / csv, f"Data/gold/{csv}")
    print("wrote", HERE / f"{NAME}.twb", "and", HERE / f"{NAME}.twbx")


if __name__ == "__main__":
    main()
