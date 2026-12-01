#!/usr/bin/env python3
import argparse, csv, json, re, sys, zipfile
from pathlib import Path
from collections import Counter, defaultdict
from statistics import median

CRITICAL_TOP_LEVEL = ["README.md","LICENSE","data.jsonl","dialogues","scores","submissions","assignment_text"]
EXPECTED_DIALOGUE_FILES = ["dialogues/f24_labeled_dialogues.jsonl","dialogues/s25_labeled_dialogues.jsonl"]
EXPECTED_SCORE_FILES = ["scores/f24_grades_released_normalized.csv","scores/s25_grades_released_normalized.csv"]
EXPECTED_SUBMISSION_FILES = ["submissions/studychats_student_submissions_cleaned_final.zip"]
REQUIRED_DIALOGUE_FIELDS = ["prompt","response","topic","messages","timestamp","chatId","userId","interactionCount","chatStartTime","chatTotalInteractionCount","llm_label","semester"]

def hsize(n):
    u=["B","KB","MB","GB","TB"]; n=float(n)
    for x in u:
        if n < 1024 or x==u[-1]: return f"{n:.2f} {x}"
        n/=1024

def label_text(o):
    x=o.get("llm_label")
    return x.get("label") if isinstance(x,dict) else x if isinstance(x,str) else None

def analyze_jsonl(path):
    r={"rows":0,"bad":0,"users":Counter(),"chats":Counter(),"topics":Counter(),"semesters":Counter(),
       "labels":Counter(),"broad":Counter(),"missing":Counter(),"sa":Counter(),"fp":set()}
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip(): continue
            try: o=json.loads(line)
            except Exception:
                r["bad"]+=1; continue
            r["rows"]+=1
            for k in REQUIRED_DIALOGUE_FIELDS:
                if k not in o or o.get(k) is None: r["missing"][k]+=1
            uid=str(o.get("userId","")).strip(); chat=str(o.get("chatId","")).strip()
            topic=str(o.get("topic","")).strip(); sem=str(o.get("semester","")).strip()
            lab=label_text(o)
            if uid: r["users"][uid]+=1
            if chat: r["chats"][chat]+=1
            if topic: r["topics"][topic]+=1
            if sem: r["semesters"][sem]+=1
            if lab:
                r["labels"][lab]+=1; r["broad"][lab.split(">",1)[0]]+=1
            if uid and topic: r["sa"][(uid,topic)]+=1
            r["fp"].add((uid,chat,str(o.get("interactionCount","")),topic,sem))
    return r

def combine(results):
    c={"rows":0,"bad":0,"users":Counter(),"chats":Counter(),"topics":Counter(),"semesters":Counter(),
       "labels":Counter(),"broad":Counter(),"missing":Counter(),"sa":Counter(),"fp":set()}
    for r in results:
        c["rows"]+=r["rows"]; c["bad"]+=r["bad"]; c["fp"].update(r["fp"])
        for k in ["users","chats","topics","semesters","labels","broad","missing","sa"]: c[k].update(r[k])
    return c

def score_info(path, dialogue_users):
    with path.open(encoding="utf-8-sig",newline="") as f:
        rd=csv.DictReader(f); cols=rd.fieldnames or []; rows=list(rd)
    cand=[c for c in cols if re.search(r"(user|student|anon|participant|^id$|_id$|id_)",c,re.I)] or cols
    best=None; bo=-1
    for c in cand:
        vals={str(r.get(c,"")).strip() for r in rows if str(r.get(c,"")).strip()}
        ov=len(vals & dialogue_users)
        if ov>bo: best,bo=c,ov
    exams=[c for c in cols if re.search(r"(exam|midterm|final|(^|[_\s])e[123]($|[_\s]))",c,re.I)]
    return {"file":path.name,"rows":len(rows),"columns":cols,"best_id_column":best,
            "overlap_with_dialogue_users":max(bo,0),"possible_exam_columns":exams}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("root"); a=ap.parse_args()
    root=Path(a.root).expanduser().resolve()
    if not root.exists(): sys.exit(f"Not found: {root}")
    out=root/"studychat_audit_outputs"; out.mkdir(exist_ok=True)

    inv=[]
    for p in sorted(root.rglob("*")):
        if "studychat_audit_outputs" in p.parts: continue
        inv.append({"path":str(p.relative_to(root)),"type":"directory" if p.is_dir() else "file",
                    "size_human":"" if p.is_dir() else hsize(p.stat().st_size)})
    with (out/"inventory.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=["path","type","size_human"]); w.writeheader(); w.writerows(inv)

    dpaths=[root/x for x in EXPECTED_DIALOGUE_FILES if (root/x).exists()]
    if not dpaths and (root/"data.jsonl").exists(): dpaths=[root/"data.jsonl"]
    results=[analyze_jsonl(p) for p in dpaths]
    c=combine(results)

    byu=defaultdict(dict)
    for (u,t),n in c["sa"].items(): byu[u][t]=n
    topics=sorted(c["topics"])
    cov=[]
    for u,d in sorted(byu.items()):
        row={"userId":u}; a1=a5=a10=0
        for t in topics:
            n=d.get(t,0); row[t]=n; a1+=n>=1; a5+=n>=5; a10+=n>=10
        row.update(assignments_ge_1=int(a1),assignments_ge_5=int(a5),assignments_ge_10=int(a10),total_utterances=sum(d.values()))
        cov.append(row)
    with (out/"student_assignment_coverage.csv").open("w",newline="",encoding="utf-8") as f:
        fields=["userId"]+topics+["assignments_ge_1","assignments_ge_5","assignments_ge_10","total_utterances"]
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(cov)

    score_infos=[score_info(root/x,set(c["users"])) for x in EXPECTED_SCORE_FILES if (root/x).exists()]
    (out/"score_files_summary.json").write_text(json.dumps(score_infos,indent=2),encoding="utf-8")

    assign={}
    abase=root/"assignment_text"
    if abase.exists():
        for semdir in sorted(p for p in abase.iterdir() if p.is_dir()):
            assign[semdir.name]={}
            for adir in sorted(p for p in semdir.iterdir() if p.is_dir()):
                files=[str(x.relative_to(root)) for x in adir.rglob("*") if x.is_file()]
                assign[semdir.name][adir.name]={"file_count":len(files),"files":files}
    (out/"assignment_tree_summary.json").write_text(json.dumps(assign,indent=2),encoding="utf-8")

    zpath=root/EXPECTED_SUBMISSION_FILES[0]
    zsum={"exists":zpath.exists()}
    if zpath.exists():
        try:
            with zipfile.ZipFile(zpath) as z:
                zsum.update(files=sum(not n.endswith("/") for n in z.namelist()),
                            total_uncompressed_bytes=sum(i.file_size for i in z.infolist()),
                            sample_names=z.namelist()[:30])
        except Exception as e: zsum["error"]=repr(e)
    (out/"submissions_zip_summary.json").write_text(json.dumps(zsum,indent=2),encoding="utf-8")

    rootcmp=None
    if (root/"data.jsonl").exists() and len(dpaths)>=2:
        rr=analyze_jsonl(root/"data.jsonl")
        rootcmp={"root_rows":rr["rows"],"semester_rows":c["rows"],
                 "root_only_fingerprints":len(rr["fp"]-c["fp"]),
                 "semester_only_fingerprints":len(c["fp"]-rr["fp"])}

    counts={
        "unique_students":len(c["users"]),
        "unique_chats":len(c["chats"]),
        "rows":c["rows"],
        "students_ge3_assignments_1plus":sum(r["assignments_ge_1"]>=3 for r in cov),
        "students_ge3_assignments_5plus":sum(r["assignments_ge_5"]>=3 for r in cov),
        "students_ge4_assignments_5plus":sum(r["assignments_ge_5"]>=4 for r in cov),
        "students_ge5_assignments_5plus":sum(r["assignments_ge_5"]>=5 for r in cov),
    }
    if cov: counts["median_utterances_per_student"]=median(r["total_utterances"] for r in cov)

    summary={"missing_top_level":[x for x in CRITICAL_TOP_LEVEL if not (root/x).exists()],
             "missing_dialogue_files":[x for x in EXPECTED_DIALOGUE_FILES if not (root/x).exists()],
             "missing_score_files":[x for x in EXPECTED_SCORE_FILES if not (root/x).exists()],
             "missing_submission_files":[x for x in EXPECTED_SUBMISSION_FILES if not (root/x).exists()],
             "counts":counts,"semesters":dict(c["semesters"]),"topics":dict(c["topics"]),
             "broad_labels":dict(c["broad"]),"missing_fields":dict(c["missing"]),
             "score_files":score_infos,"root_data_comparison":rootcmp}
    (out/"audit_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")

    md=["# StudyChat Local Audit","",f"Dataset root: `{root}`","","## Resource completeness",
        f"- Missing top-level resources: {summary['missing_top_level'] or 'None'}",
        f"- Missing dialogue files: {summary['missing_dialogue_files'] or 'None'}",
        f"- Missing score files: {summary['missing_score_files'] or 'None'}",
        f"- Missing submission archive: {summary['missing_submission_files'] or 'None'}","",
        "## Dialogue summary"]
    for k,v in counts.items(): md.append(f"- {k}: **{v}**")
    md += ["",f"- Semesters: `{dict(c['semesters'])}`",f"- Topics: `{dict(c['topics'])}`",
           f"- Missing required fields: `{dict(c['missing'])}`","","## Broad dialogue labels"]
    for k,v in c["broad"].most_common(): md.append(f"- {k}: {v}")
    md += ["","## Score linkage"]
    for s in score_infos:
        md += [f"### {s['file']}",f"- Rows: {s['rows']}",f"- Best ID column: `{s['best_id_column']}`",
               f"- Dialogue-user overlap: {s['overlap_with_dialogue_users']}",
               f"- Possible exam columns: `{s['possible_exam_columns']}`"]
    md += ["","## Assignment materials"]
    for sem,aas in assign.items():
        md.append(f"### {sem}")
        for a,meta in aas.items(): md.append(f"- {a}: {meta['file_count']} files")
    md += ["","## Submission archive",f"- Exists: {zsum.get('exists')}"]
    if zsum.get("exists"):
        md += [f"- Files inside ZIP: {zsum.get('files',0)}",
               f"- Uncompressed size: {hsize(zsum.get('total_uncompressed_bytes',0))}"]
    if rootcmp:
        md += ["","## Root data.jsonl vs semester files"]
        for k,v in rootcmp.items(): md.append(f"- {k}: {v}")
    md += ["","## Go/no-go note",
           "The key early feasibility question is whether enough students have repeated use across multiple assignments AND linked later assessment scores. Do not lock the mixed-effects model until that linkage and missingness are confirmed."]
    (out/"audit_report.md").write_text("\n".join(md),encoding="utf-8")
    print(f"Audit complete: {out/'audit_report.md'}")

if __name__=="__main__":
    main()
