import os
import re
import json
import shutil
import zipfile
import xml.etree.ElementTree as ET


def main():
    base_out = r"d:\Dibya Jyoti Practice\heart of life"
    for sub in ["data", "static/videos", "static/docs", "static/images", "templates", "scripts"]:
        os.makedirs(os.path.join(base_out, sub), exist_ok=True)

    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

    # 1. Extract 19 experiments from Static_Kits_Manual_CSIR-IMMT made by me.docx
    manual_path = r"d:\Dibya Jyoti Practice\PLC Programming\Static_Kits_Manual_CSIR-IMMT made by me.docx"
    with zipfile.ZipFile(manual_path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    body = root.find("w:body", ns)

    exps = []
    cur = None
    mode = None
    for child in body:
        tag = child.tag.split("}")[-1]
        if tag == "p":
            txt = "".join(t.text for t in child.findall(".//w:t", ns) if t.text).strip()
            if not txt:
                continue
            m = re.match(r"^(\d{2})\.\s+(.+)$", txt)
            if m and int(m.group(1)) <= 19 and len(txt) < 48 and not txt.endswith("1"):
                if cur:
                    exps.append(cur)
                cur = {
                    "id": int(m.group(1)),
                    "title": m.group(2).strip(),
                    "task": "",
                    "sequence": [],
                    "io": [],
                    "commissioning": [],
                    "truth_table": [],
                }
                mode = None
            elif cur:
                if txt == "Task":
                    mode = "task"
                elif txt == "Sequence of Operation":
                    mode = "seq"
                elif txt == "Input / Output List":
                    mode = "io"
                elif txt == "Commissioning Steps":
                    mode = "comm"
                elif txt in ("Panel Layout", "PLC Tags and Ladder Logic Program", "Truth Table", "Program"):
                    mode = None
                elif txt.startswith("Benefits of These Applications"):
                    exps.append(cur)
                    cur = None
                    break
                else:
                    if mode == "task":
                        cur["task"] += (" " if cur["task"] else "") + txt
                    elif mode == "seq":
                        cur["sequence"].append(txt)
                    elif mode == "comm":
                        cur["commissioning"].append(txt)
        elif tag == "tbl" and cur:
            rows = []
            for tr in child.findall(".//w:tr", ns):
                cells = [
                    "".join(t.text for t in tc.findall(".//w:t", ns) if t.text).strip()
                    for tc in tr.findall(".//w:tc", ns)
                ]
                rows.append(cells)
            if rows and len(rows[0]) == 2 and "Address" in rows[0][0]:
                cur["io"] = [{"address": r[0], "description": r[1]} for r in rows[1:] if len(r) >= 2]
            elif rows and len(rows[0]) >= 3:
                cur["truth_table"] = rows

    # Categorize experiments
    cat_map = {
        1: "Basic Applications", 2: "Basic Applications", 3: "Basic Applications", 4: "Basic Applications",
        5: "Motor & Starter Controls", 6: "Motor & Starter Controls", 7: "Motor & Starter Controls",
        8: "Automation Systems", 9: "Automation Systems", 10: "Automation Systems",
        11: "Industrial Processes", 12: "Industrial Processes", 13: "Industrial Processes",
        14: "Industrial Processes", 15: "Industrial Processes",
        16: "Tank & Thermal Systems", 17: "Tank & Thermal Systems",
        18: "Advanced Process Control", 19: "Advanced Process Control",
    }
    for e in exps:
        e["category"] = cat_map.get(e["id"], "PLC Lab")

    # 2. Extract 5-Day Training Plan
    plan_path = r"d:\Dibya Jyoti Practice\1 PLC AND SCADA 5 DAY TRAINING PALN\PLC_and_SCADA_5_Day_Training_Plan.docx"
    with zipfile.ZipFile(plan_path) as z:
        troot = ET.fromstring(z.read("word/document.xml"))
    tbody = troot.find("w:body", ns)
    schedule_rows = []
    plan_paras = []
    for child in tbody:
        tag = child.tag.split("}")[-1]
        if tag == "p":
            txt = "".join(t.text for t in child.findall(".//w:t", ns) if t.text).strip()
            if txt:
                plan_paras.append(txt)
        elif tag == "tbl":
            rows = []
            for tr in child.findall(".//w:tr", ns):
                cells = [
                    "".join(t.text for t in tc.findall(".//w:t", ns) if t.text).strip()
                    for tc in tr.findall(".//w:tc", ns)
                ]
                rows.append(cells)
            if rows and "Day" in rows[0][0]:
                schedule_rows = [
                    {
                        "day": r[0],
                        "focus": r[1] if len(r) > 1 else "",
                        "morning": r[2] if len(r) > 2 else "",
                        "afternoon": r[3] if len(r) > 3 else "",
                    }
                    for r in rows[1:]
                ]

    # 3. Extract PPTX slide outlines from immt training final (skip any invalid zips)
    decks = []
    for pptx_dir in [
        r"d:\Dibya Jyoti Practice\1 PLC AND SCADA 5 DAY TRAINING PALN\immt training final",
        r"d:\Dibya Jyoti Practice\1 PLC AND SCADA 5 DAY TRAINING PALN",
    ]:
        if not os.path.isdir(pptx_dir):
            continue
        for fn in sorted(os.listdir(pptx_dir)):
            if not fn.endswith(".pptx") or fn.startswith("~$"):
                continue
            p = os.path.join(pptx_dir, fn)
            try:
                with zipfile.ZipFile(p) as z:
                    slides = sorted(
                        [n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)],
                        key=lambda x: int(re.search(r"\d+", x).group()),
                    )
                    slide_titles = []
                    for s in slides:
                        r = ET.fromstring(z.read(s))
                        txts = [
                            t.text.strip()
                            for t in r.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}t")
                            if t.text and t.text.strip()
                        ]
                        title = txts[0] if txts else f"Slide {len(slide_titles) + 1}"
                        snippet = " · ".join(txts[1:4])[:160]
                        slide_titles.append({"title": title, "snippet": snippet})
                if slide_titles and not any(d["filename"] == fn for d in decks):
                    day_m = re.search(r"Day(\d)", fn)
                    day_num = int(day_m.group(1)) if day_m else len(decks) + 1
                    decks.append({"day": day_num, "filename": fn, "slide_count": len(slides), "slides": slide_titles})
            except zipfile.BadZipFile:
                continue
    decks.sort(key=lambda d: d["day"])

    # 4. Extract OPC UA tags from SCADA SYSTEM5.0.PLC_1.OPCUA.xml
    opcua_path = r"d:\Dibya Jyoti Practice\a PLC programs\SCADA SYSTEM5.0.PLC_1.OPCUA.xml"
    tree = ET.parse(opcua_path)
    oroot = tree.getroot()
    opcua_tags = []
    for el in oroot.iter():
        if el.tag.endswith("UAVariable"):
            nid = el.attrib.get("NodeId", "")
            bn = el.attrib.get("BrowseName", "")
            dt = el.attrib.get("DataType", "")
            dn = ""
            for ch in el:
                if ch.tag.endswith("DisplayName") and ch.text:
                    dn = ch.text.strip()
            if nid.startswith('ns=3;s="'):
                opcua_tags.append({"node_id": nid, "name": dn or bn, "data_type": dt})

    # 5. Inventory TIA Portal projects
    tia_projects = []
    ap_root = r"d:\Dibya Jyoti Practice\a PLC programs"
    for d in sorted(os.listdir(ap_root)):
        full = os.path.join(ap_root, d)
        if os.path.isdir(full):
            ap_files = [f for f in os.listdir(full) if f.endswith(".ap19")]
            if ap_files:
                tia_projects.append({"folder": d, "project_file": ap_files[0]})

    # 6. Copy PDF reference docs to static/docs
    docs_list = []
    pdf_sources = [
        (r"d:\Dibya Jyoti Practice\1 PLC AND SCADA 5 DAY TRAINING PALN\PLC_and_SCADA_5_Day_Training_Plan.pdf", "5-Day PLC & SCADA Training Plan (CSIR-IMMT)"),
        (r"d:\Dibya Jyoti Practice\plc pdf of all program\door bell hmi.pdf", "Exp 01: Door Bell HMI Design PDF"),
        (r"d:\Dibya Jyoti Practice\plc pdf of all program\door bell program.pdf", "Exp 01: Door Bell Ladder Program PDF"),
        (r"d:\Dibya Jyoti Practice\plc pdf of all program\exp1 by s.pdf", "Exp 01: Door Bell Lab Sheet PDF"),
        (r"d:\Dibya Jyoti Practice\plc pdf of all program\exp2 by s.pdf", "Exp 02: Light Switching Program PDF"),
        (r"d:\Dibya Jyoti Practice\plc pdf of all program\exp 3 by s.pdf", "Exp 03: Silo Control Program PDF"),
        (r"d:\Dibya Jyoti Practice\plc pdf of all program\exp 4 by s.pdf", "Exp 04: 7-Segment Display Program PDF"),
    ]
    for src, label in pdf_sources:
        if os.path.exists(src):
            fn = os.path.basename(src)
            dst = os.path.join(base_out, "static/docs", fn)
            shutil.copy2(src, dst)
            docs_list.append({"filename": fn, "label": label, "size_kb": round(os.path.getsize(dst) / 1024, 1), "url": f"/static/docs/{fn}"})

    # 7. Extract PLC BASICS.docx chapters
    basics_chapters = []
    basics_path = r"d:\Dibya Jyoti Practice\PLC Programming\PLC BASICS.docx"
    if os.path.exists(basics_path):
        with zipfile.ZipFile(basics_path) as z:
            broot = ET.fromstring(z.read("word/document.xml"))
        bparas = [
            "".join(t.text for t in p.findall(".//w:t", ns) if t.text).strip()
            for p in broot.findall(".//w:p", ns)
        ]
        bparas = [p for p in bparas if p]
        cur_ch = None
        for bp in bparas[14:]:
            if re.match(r"^(Introduction to PLC Ladder Diagrams|Chapter \d.*)$", bp):
                if cur_ch:
                    basics_chapters.append(cur_ch)
                cur_ch = {"title": bp, "highlights": []}
            elif cur_ch and len(cur_ch["highlights"]) < 6 and len(bp) > 25:
                cur_ch["highlights"].append(bp[:240])
        if cur_ch:
            basics_chapters.append(cur_ch)

    kb = {
        "experiments": exps,
        "training_schedule": schedule_rows,
        "training_plan_notes": plan_paras,
        "decks": decks,
        "opcua_tags": opcua_tags,
        "tia_projects": tia_projects,
        "docs": docs_list,
        "basics_chapters": basics_chapters,
    }
    out_json = os.path.join(base_out, "data/plc_knowledge_base.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(kb, f, indent=2, ensure_ascii=False)
    print(f"OK: {len(exps)} experiments, {len(schedule_rows)} schedule days, {len(decks)} decks, {len(opcua_tags)} OPC UA tags, {len(tia_projects)} TIA projects, {len(docs_list)} PDFs")


if __name__ == "__main__":
    main()
