"""One-page HTML report: deal health over time, risks, next steps and themes across deals."""
import html
from pathlib import Path
from typing import Dict, List

from .rollup import Deal, themes
from .schema import ELEMENTS

LABEL = {"metrics": "Metrics", "economic_buyer": "Economic buyer", "decision_criteria": "Decision criteria",
         "decision_process": "Decision process", "paper_process": "Paper process", "identify_pain": "Identify pain",
         "champion": "Champion", "competition": "Competition"}
CELL = {0: "#f1f3f6", 1: "#d8e6f3", 2: "#8fb9a8", 3: "#0f6b4f"}
STATUS = {"Strong": "#0f6b4f", "Developing": "#9a5b00", "Early or at risk": "#a3261e"}


def esc(s) -> str:
    return html.escape(str(s))


def deal_block(d: Deal) -> str:
    head = "".join(f'<th>{esc(c.date or c.id)}</th>' for c in d.calls)
    rows = ""
    for e in ELEMENTS:
        cells = ""
        for x in d.extractions:
            s = x["meddpicc"][e]["score"]
            cells += (f'<td><span class="cell" style="background:{CELL[s]};color:{"#fff" if s == 3 else "#14213d"}" '
                      f'title="{esc(x["meddpicc"][e]["evidence"])}">{s}</span></td>')
        rows += f"<tr><th scope=row>{LABEL[e]}</th>{cells}</tr>"
    totals = d.totals()
    rows += "<tr class=total><th scope=row>Total out of 24</th>" + "".join(f"<td>{t}</td>" for t in totals) + "</tr>"

    x = d.latest
    risks = d.risks() + [r for r in x["risks"] if r not in d.risks()]
    risk_html = "".join(f"<li>{esc(r)}</li>" for r in risks) or '<li class="muted">None flagged.</li>'
    steps = "".join(f'<li>{esc(n["action"])} <span class="muted">({esc(n["owner"])}{", due " + esc(n["due"]) if n.get("due") else ", no date"})</span></li>'
                    for n in x["next_steps"]) or '<li class="muted">None agreed.</li>'
    objs = "".join(f'<li><b>{esc(o["category"].replace("_", " "))}</b>: “{esc(o["quote"])}”</li>' for o in x["objections"]) \
        or '<li class="muted">None raised.</li>'
    return f'''<section class="deal">
<div class="deal-head"><h2>{esc(d.name)}</h2><span class="status" style="color:{STATUS[d.status]}">{d.status} · {totals[-1]}/24</span></div>
<p class="summary">{esc(x["summary"])}</p>
<div class="cols"><div><table class="heat"><thead><tr><th></th>{head}</tr></thead><tbody>{rows}</tbody></table>
<p class="muted small">Hover a score to see the evidence.</p></div>
<div><h3>Risks</h3><ul>{risk_html}</ul><h3>Next steps (latest call)</h3><ul>{steps}</ul><h3>Objections (latest call)</h3><ul>{objs}</ul></div></div>
</section>'''


def bars(counter, label_fn=lambda k: k) -> str:
    if not counter:
        return '<p class="muted">None.</p>'
    top = max(counter.values())
    return "".join(f'<div class="bar"><span class="k">{esc(label_fn(k))}</span><span class="b"><i style="width:{100 * v / top:.0f}%"></i></span><span class="v">{v}</span></div>'
                   for k, v in counter.most_common())


def write_html(deals: List[Deal], out: Path, source: str) -> Path:
    t = themes(deals)
    calls = sum(len(d.calls) for d in deals)
    at_risk = sum(d.status == "Early or at risk" or len(d.risks()) >= 3 for d in deals)
    page = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Call insights</title><style>
*{{box-sizing:border-box}} body{{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:#14213d;line-height:1.45}}
.wrap{{max-width:1100px;margin:0 auto;padding:28px 20px 48px}} h1{{font-size:2rem;margin:0 0 4px;letter-spacing:-.02em}} .lede,.muted{{color:#5b6475}} .small{{font-size:.78rem}}
.kpis{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid #14213d;border-bottom:1px solid #dcdfe5;margin:16px 0 28px}}
.kpis div{{padding:12px 12px 12px 0}} .kpis div+div{{border-left:1px solid #dcdfe5;padding-left:12px}} .kpis span{{display:block;font-size:.8rem;color:#5b6475}} .kpis b{{font-size:1.45rem;color:#0f6b4f}}
.deal{{margin:0 0 34px}} .deal-head{{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid #14213d;padding-bottom:6px;gap:12px}}
.deal h2{{margin:0;font-size:1.25rem}} .status{{font-weight:800}} .summary{{color:#3a4560;max-width:80ch}}
.cols{{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:28px}} h3{{font-size:.9rem;margin:4px 0 4px}} ul{{margin:0 0 12px;padding-left:18px;font-size:.9rem}}
table.heat{{border-collapse:collapse;font-size:.85rem;width:100%}} .heat th,.heat td{{padding:5px 8px 5px 0;border-bottom:1px solid #e6e8ed;text-align:left}} .heat thead th{{color:#5b6475;font-weight:500;font-size:.78rem}}
.cell{{display:inline-block;width:28px;text-align:center;font-weight:700;padding:2px 0;cursor:help}} tr.total td,tr.total th{{font-weight:800;border-bottom:1px solid #14213d}}
.themes{{display:grid;grid-template-columns:1fr 1fr;gap:28px;border-top:1px solid #14213d;padding-top:10px}} .bar{{display:grid;grid-template-columns:140px 1fr 30px;gap:8px;align-items:center;font-size:.88rem;margin:6px 0}}
.bar .b{{background:#f1f3f6;height:12px}} .bar i{{display:block;height:12px;background:#14213d}} .bar .v{{text-align:right;font-weight:700}}
@media(max-width:820px){{.cols,.themes{{grid-template-columns:1fr}}.kpis{{grid-template-columns:1fr 1fr}}.kpis div+div{{border-left:0;padding-left:0}}}}
</style></head><body><div class="wrap">
<h1>Call insights</h1><p class="lede">{calls} calls across {len(deals)} deals, extracted into MEDDPICC evidence, risks and next steps. Source: {esc(source)}.</p>
<div class="kpis"><div><span>Calls analysed</span><b>{calls}</b></div><div><span>Deals</span><b>{len(deals)}</b></div>
<div><span>Deals needing attention</span><b style="color:#a3261e">{at_risk}</b></div>
<div><span>Most common objection</span><b>{esc(t["objections"].most_common(1)[0][0].replace("_", " ")) if t["objections"] else "None"}</b></div></div>
{"".join(deal_block(d) for d in deals)}
<div class="themes"><div><h2 style="font-size:1.1rem">Objections across all calls</h2>{bars(t["objections"], lambda k: k.replace("_", " ").capitalize())}</div>
<div><h2 style="font-size:1.1rem">Competitors, by number of deals</h2>{bars(t["competitors"], lambda k: k.capitalize() if k in ("status quo", "build in-house") else k.title())}</div></div>
<p class="muted small" style="margin-top:28px">Built with <a href="https://github.com/Madangk/call-insights" style="color:#0f6b4f">call-insights</a> by Madan Gopal Koushik. Transcripts are fictional.</p>
</div></body></html>'''
    path = Path(out) / "report.html"
    path.write_text(page, encoding="utf-8")
    return path
