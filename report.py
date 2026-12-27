"""Self-contained, script-free HTML export for BOM review."""
from html import escape as esc

LABELS = dict(value="参数", comment="注释", footprint="封装", part="供应商料号",
              mpn="制造商料号", fit="装配", price="单价")
KINDS = dict(added="新增", removed="移除", changed="修改", same="不变")

CSS = """
*{box-sizing:border-box}
body{margin:0;color:#183249;background:#f5f7f8;font:16px/1.65 "Microsoft YaHei",sans-serif}
main{width:min(1120px,94%);margin:auto;padding:32px 0 48px}
header,aside,article,nav{border-radius:14px;padding:18px 28px}
header{background:#112e42;color:#fff;border-left:8px solid #22b59e}
header div{color:#99dfd2;font:600 14px/2 Consolas,monospace;letter-spacing:2px}
h1,h2,p{margin:0}h1{font-size:30px}h2{font-size:19px;margin:0 0 12px}
nav{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;padding:14px 0}
nav span,article{background:white;border:1px solid #dbe4e8}
nav span{padding:12px 20px;border-radius:12px;color:#486276}
nav b{font:700 30px/1.25 Consolas,monospace;margin-right:12px;color:#007568}
aside{background:#fff1dc;color:#7c401b;border:1px solid #f4d09c}
aside.ok{background:#e2f6ef;color:#006b59;border-color:#c2eadf}
aside h2{margin:0}article{margin-top:16px;overflow-x:auto}
table{width:100%;border-collapse:collapse;text-align:left}
td,th{padding:10px 12px;border-bottom:1px solid #e3e9ed;vertical-align:top}
th{font-size:14px;color:#526879;background:#f3f7f8}
td{min-width:68px;overflow-wrap:anywhere}td:first-child{min-width:78px}
b,code{font-weight:bold}small,footer{color:#546c7b}
code{color:#045b57}footer{margin:16px 4px;font-size:14px}
@media(max-width:660px){nav{grid-template-columns:1fr 1fr}article,aside,header{padding:14px}td,th{padding:8px}h1{font-size:24px}}
@media print{body{background:white;font-size:11pt}header,header div{color:#183249}tr{break-inside:avoid}main{width:100%}}
"""


def cell(item, fields):
    if not item:
        return "—"
    def show(k):
        if k == "fit":
            return "装配" if item[k] else "不装配"
        return esc(item[k] or "未填")
    keys = fields or [k for k in LABELS if k == "fit" or item[k]]
    return "<br>".join(f"{LABELS[k]}　<b>{show(k)}</b>" for k in keys) + \
           f"<br><small>第 {item['line']} 行</small>"


def render(report, before, after):
    summary = "".join(f"<span><b>{report['counts'][k]}</b>{v}</span>"
                      for k, v in KINDS.items())
    risks = report["risks"]
    review = "".join(f"<p><b>{esc(r['ref'])}</b>　新版第 {r['line']} 行　{esc(r['reason'])}</p>"
                     for r in risks)
    rows = []
    for c in report["changes"]:
        rows.append(f"<tr><td><code>{esc(c['ref'])}</code></td><td>{KINDS[c['kind']]}</td>"
                    f"<td>{cell(c['old'], c['fields'])}</td><td>{cell(c['new'], c['fields'])}</td></tr>")
    purchase = "".join(f"<tr><td>{esc(k)}</td><td><b>{v:+d}</b></td></tr>"
                       for k, v in report["purchase_delta"].items())
    cost = report["cost_cny"]
    price = ("有已装器件缺少单价，无法计算整板差额。" if cost["delta"] is None else
             f"旧版 ¥{cost['old']}　新版 ¥{cost['new']}　差额 ¥{cost['delta']}")
    empty = '<tr><td colspan="4">两份清单的位号与已识别字段一致。</td></tr>'
    empty_qty = '<tr><td colspan="2">已知料号没有净变化。</td></tr>'
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>BoardDelta · 物料改版核对</title><style>{CSS}</style><main>
<header><div>BOARDDELTA　 /　 BOM REVIEW</div><h1>物料改版核对</h1>
<p>{esc(before)}　→　{esc(after)}</p></header>
<nav>{summary}</nav><aside class="{'warn' if risks else 'ok'}">
<h2>待核对　{len(risks)} 项</h2>{review}</aside>
<article><h2>逐位号变更</h2><table><thead><tr><th>位号</th><th>状态</th>
<th>旧版</th><th>新版</th></tr></thead><tbody>{''.join(rows) or empty}</tbody></table></article>
<article><h2>单板采购增减</h2><p>{price}</p>
<small>仅统计有供应商料号且装配的器件。数量为新版减旧版。</small>
<table><tr><th>供应商料号</th><th>数量变化</th></tr>{purchase or empty_qty}</table></article>
<footer>仅比较物料清单。请另行确认焊盘、电气参数及实际采购价格。</footer></main></html>"""
