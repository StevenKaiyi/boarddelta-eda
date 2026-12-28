"""Render a portable, offline BOM review."""
from html import escape as esc
from review_panel import shell, TRACES

LABELS = dict(value="参数", comment="注释", footprint="封装", part="供应商料号",
              mpn="制造商料号", fit="装配", price="单价")
KINDS = dict(added="新增", removed="移除", changed="修改", same="不变")


def cell(item, fields):
    if not item:
        return "—"

    def show(k):
        if k == "fit":
            return "装配" if item[k] else "不装配"
        return esc(item[k] or "未填")

    keys = fields or [k for k in LABELS if k != "fit" and item[k] or k == "fit" and not item[k]]
    return "<br>".join(f"<i>{LABELS[k]}</i>　<strong>{show(k)}</strong>" for k in keys) + \
           f"<small>第 {item['line']} 行</small>"


def signed(n):
    return f'<strong class="{"plus" if n > 0 else "minus"}">{n:+,}</strong>' if n else "0"


def render(report, before, after):
    batch = report["batch"]
    risks = report["risks"]
    refs = {r["ref"] for r in risks}
    counts = report["counts"]
    summary = "".join(f"<span><b>{counts[k]:,}</b>{v}</span>" for k,v in KINDS.items())
    summary += f"<span><b>{len(refs):,}</b>待核对位号</span>"
    review = "".join(f'<p><a href="#r-{esc(r["ref"])}">{esc(r["ref"])}</a>'
                     f'{esc(r["reason"])}　·　新版第 {r["line"]} 行</p>' for r in risks)
    items = list(report["changes"]) + report.get("unchanged_risks", [])
    rows = []
    for c in items:
        ref, kind = c["ref"], c["kind"]
        search = " ".join([ref]+[str(x) for side in ("old", "new")
                                for x in (c[side] or {}).values()])
        flag = ' data-risk' if ref in refs else ''
        rows.append(f'<tr data-kind="{kind}"{flag} id="r-{esc(ref)}" data-match="{esc(search.upper())}">'
                    f'<td>{esc(ref)}</td><td><em class="{kind}">{KINDS[kind]}</em></td>'
                    f'<td>{cell(c["old"],c["fields"])}</td><td>{cell(c["new"],c["fields"])}</td></tr>')
    buttons = ''.join(f'<button data-filter="{k}" type="button" aria-pressed="{str(k=="all").lower()}">{s}</button>'
                      for k,s in (("all","全部"),("risk","待核对"),("changed","修改"),("added","新增"),("removed","移除")))
    purchase = []
    for entry in report["trace"]:
        n = entry["delta"]
        part = esc(entry["part"])
        move = '<br><em class="moved">总量相同</em>' if not n else ''
        lost, gained = (esc("、".join(entry[k])) or "—" for k in ("lost","gained"))
        purchase.append(f'<tr><td>{part}{move}</td><td>{entry["before"]} → {entry["after"]}</td>'
                        f'<td>{lost}</td><td>{gained}</td><td>{signed(n)}</td><td>{signed(n*batch["boards"])}</td></tr>')
    cost = report["cost_cny"]
    price = ("已装器件缺单价，整板及批量差额暂不估算。" if cost["delta"] is None else
             f'单板 ¥{cost["old"]} → ¥{cost["new"]}　差额 ¥{cost["delta"]}　'
             f'<strong class="money">{batch["boards"]:,} 块合计差额 ¥{batch["delta_cny"]}</strong>')
    missing = "　".join(f"{label} {esc('、'.join(report['missing_codes'][k]))}"
                       for k,label in (("old","旧版"),("new","新版")) if report["missing_codes"][k])
    missing = f"<p>未计入料号用量的已装器件　{missing}</p>" if missing else ""
    no_changes = '<tr><td colspan="4">两份清单的位号和已识别字段一致。</td></tr>'
    no_trace = '<tr><td colspan="6">已知料号的装配位置没有变化。</td></tr>'
    return shell(f"""<section class="hero">{TRACES}<div><h1>物料改版核对</h1>
<p>{esc(before)}　 →　 {esc(after)}　 ·　 {batch['boards']:,} 块板</p>
<div class="metrics">{summary}</div></div></section>
<aside class="{'warn' if risks else 'ok'}"><h2>{'待核对　'+str(len(risks))+' 项' if risks else '未发现需要复核的风险项'}</h2>{review}</aside>
<article><div><div class="toolbar"><h2>位号变更与复核</h2><small aria-live="polite" id="shown"></small></div>
<div class="tools">{buttons}<input type="search" id="query" aria-label="搜索位号、料号或参数" placeholder="搜索位号、料号或参数"></div></div>
<div class="scroll"><table><thead><tr><th>位号</th><th>状态</th><th>旧版</th><th>新版</th></tr></thead>
<tbody id="placements">{''.join(rows) or no_changes}</tbody></table><p id="nothing" hidden>没有符合筛选条件的位号</p></div></article>
<article><div><h2>用量与位号去向</h2><p class="sub">{price}</p>{missing}
<small>仅计算已装配且有供应商料号的器件。移出和移入列保留数量抵消的变更。</small></div>
<div class="scroll"><table><thead><tr><th>供应商料号</th><th>每板用量</th><th>移出</th><th>移入</th>
<th>单板增减</th><th>{batch['boards']:,} 块增减</th></tr></thead><tbody>{''.join(purchase) or no_trace}</tbody></table></div></article>""")
