"""Run trusted transient netlists. Python 3.10+, ngspice, numpy, spicelib."""
import argparse
import csv
import hashlib
import html
import itertools
import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from spicelib import RawRead


def num(x):
    if type(x) not in (float, int) or not math.isfinite(x):
        raise ValueError(f"Expected finite number: {x!r}")
    return x


def measure(t, y, rule):
    a, b = map(num, rule["window_s"])
    keep = (t > a) & (t < b)
    if not (0 <= t[0] <= a < b <= t[-1]+1e-12 and keep.any()):
        raise ValueError(f"Incomplete window {a}..{b}")
    x = np.r_[a, t[keep], b]
    v = np.r_[np.interp(a,t,y), y[keep], np.interp(b,t,y)]
    if not np.isfinite(y).all():
        raise ValueError("Invalid trace")
    lo, hi = rule.get("min"), rule.get("max")
    if lo is not None and hi is not None and num(lo) > num(hi):
        raise ValueError("Reversed limits")
    i, j = v.argmin(), v.argmax()
    bad = (lo is not None and v[i] < num(lo)) or (hi is not None and v[j] > num(hi))
    state = "UNKNOWN" if lo is hi is None else ("FAIL" if bad else "PASS")
    return dict(rule, low=float(v[i]), high=float(v[j]), t_low=float(x[i]),
                t_high=float(x[j]), status=state)


def cases(cfg):
    axes = cfg.get("sweep", {})
    if axes.keys()-cfg["params"].keys() or not all(axes.values()):
        raise ValueError("Empty or unknown axis")
    for name, changes in cfg.get("cases", {"base": {}}).items():
        if changes.keys()-cfg["params"].keys() or changes.keys() & axes.keys():
            raise ValueError(f"Unknown or swept override in {name}")
        for row in itertools.product(*axes.values()):
            yield name, cfg["params"] | changes | dict(zip(axes, row))


def run(plan, out, job):
    cfg, template, models = plan
    idx, (label, params) = job
    folder = out / f"{idx:03d}"
    folder.mkdir()
    r = dict(id=idx, case=label, params=params, checks=[], warnings=[])
    try:
        net = re.sub(r"@(\w+)@", lambda m: str(num(params[m[1]])), template)
        for name, data in models.items():
            (folder/name).write_bytes(data)
        (folder/"run.cir").write_text(net,encoding="utf8")
        cmd = [os.environ.get("NGSPICE_BINARY","ngspice"),"-n","-b","-o","run.log","-r","run.raw","run.cir"]
        if cfg.get("pspice"):
            cmd[1:1] = ["-D","ngbehavior=ps"]
        r["command"] = cmd
        with (folder/"console.txt").open("wb") as console:
            p = subprocess.run(cmd,cwd=folder,stdout=console,stderr=subprocess.STDOUT,
                               timeout=cfg.get("timeout_s",120))
        log = "\n".join((folder/f).read_text(errors="replace") for f in ("run.log","console.txt"))
        r["warnings"] = [x[:250] for x in log.splitlines() if "warning" in x.lower()][:12]
        if p.returncode or re.search(r"(?im)^\s*(fatal|error\b)|timestep too small|simulation aborted|simulation interrupted|analysis aborted",log):
            raise RuntimeError("ngspice failed; see run.log and console.txt")
        with (folder/"run.raw").open("rb") as f:
            header = f.read(2048).decode(errors="ignore")
        r["engine"] = next((line for line in header.splitlines() if line.startswith("Command:")), "ngspice")
        raw = RawRead(folder/"run.raw",dialect="ngspice")
        if raw.get_trace_names()[0].lower() != "time" or len(raw.get_steps()) != 1:
            raise ValueError("Expected one transient analysis")
        t = np.asarray(raw.get_axis(),dtype=float)
        if not np.isfinite(t).all() or (np.diff(t)<=0).any() or t[-1]<num(cfg["stop_s"])-1e-12:
            raise ValueError("Invalid or incomplete time axis")
        if t[-1] > cfg["stop_s"] + 1e-12:
            raise ValueError("Transient duration exceeds configured stop_s")
        for rule in cfg["checks"]:
            r["checks"].append(measure(t,raw.get_wave(rule["signal"]),rule))
        states = {c["status"] for c in r["checks"]}
        r["status"] = next(s for s in ("FAIL","UNKNOWN","PASS") if s in states)
    except Exception as exc:
        r.update(status="ERROR",error=str(exc))
    return r


def report(out, cfg, rows):
    esc = html.escape
    page = ['<!doctype html><meta charset="utf-8"><style>body{font:15px system-ui;margin:4%;color:#173247}table{border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #ccd}th{background:#eef7fa}.PASS{color:teal}.FAIL,.ERROR{color:#ad2615}</style>',
            '<h1>'+esc(cfg["title"])+'</h1>', '<p>'+esc(cfg["scope"])+'</p>',
            '<p>Limits apply only to the specified model and windows. Review warnings below.</p>',
            '<table><tr><th>Case / log<th>Check<th>Window (s)<th>Min @ s<th>Max @ s<th>Limits<th>Result</tr>']
    with (out/"metrics.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.writer(f)
        names = "name signal low t_low high t_high min max status source".split()
        writer.writerow(["id","case",*names,"error"])
        for r in rows:
            idx = r["id"]
            for c in r["checks"] + ([{"status":"ERROR"}] if "error" in r else []):
                writer.writerow([idx,r["case"],*(c.get(k) for k in names),r.get("error")])
                ref = f'{idx} {esc(r["case"])}'
                if (out/f"{idx:03d}"/"run.log").exists():
                    ref = f'<a href="{idx:03d}/run.log">{ref}</a>'
                cells = [ref,esc(c.get("name",r.get("error"))),esc(str(c.get("window_s","")))]
                for k in ("low","high"):
                    cells.append(f'{c[k]:.6g} @ {c["t_"+k]:.5g}' if k in c else "")
                cells.append(esc(f'{c.get("min","–")} … {c.get("max","–")}'))
                page.append('<tr><td>'+'<td>'.join(cells)+f'<td class="{c["status"]}">{c["status"]}</tr>')
    page.append("</table><h2>Acceptance basis</h2>")
    for c in cfg["checks"]:
        page.append("<p>"+esc(c["name"]+" — "+c["signal"]+" — "+c["source"])+"</p>")
    for r in rows:
        page.append("<details><summary>"+esc(f'{r["id"]} {r["case"]} {r["status"]} ({len(r["warnings"])} warnings)')+"</summary>"+esc(str(r["params"]))+"<br>"+"<br>".join(map(esc,r["warnings"]))+"</details>")
    (out/"report.html").write_text("\n".join(page),encoding="utf8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--jobs",type=int,default=1)
    args = ap.parse_args()
    root = args.config.resolve().parent
    out = args.out.resolve()
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    jobs = list(enumerate(cases(cfg),1))
    if not jobs or num(cfg["stop_s"]) <= 0 or not cfg["checks"]:
        raise ValueError("Empty plan or invalid stop time")
    for c in cfg["checks"]:
        if not c["name"] or not c["source"]:
            raise ValueError("Document metric and acceptance basis")
    files = [args.config.resolve(),root/cfg["template"]]
    template = files[1].read_text(encoding="utf8")
    if set(re.findall(r"@(\w+)@",template)) != cfg["params"].keys():
        raise ValueError("Template and parameter names differ")
    models = {}
    for name in cfg.get("models",[]):
        if not re.fullmatch(r"[\w.-]+\.(lib|sub|mod|inc)",name,re.I):
            raise ValueError("Supply a sibling model filename")
        files.append(root/name)
        models[name] = files[-1].read_bytes()
    hashes = {x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in files}
    out.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(lambda j: run((cfg,template,models),out,j),jobs))
    (out/"summary.json").write_text(json.dumps(dict(plan=cfg,sha256=hashes,results=rows),
        allow_nan=False,ensure_ascii=False,indent=2),encoding="utf8")
    report(out,cfg,rows)
    print({s:sum(r["status"]==s for r in rows) for s in ("PASS","FAIL","UNKNOWN","ERROR")})
    return max({"PASS":0,"FAIL":1,"UNKNOWN":2,"ERROR":3}[r["status"]] for r in rows)


if __name__ == "__main__":
    try:
        code = main()
    except Exception as exc:
        print(exc,file=sys.stderr)
        code = 3
    sys.exit(code)
