"""Self-contained local report. User input is never interpolated into JavaScript."""
from base64 import b64encode
from hashlib import sha256
from html import escape as esc

STYLE = """
:root{--ink:#122f3c;--muted:#506979;--teal:#00786c;--line:#d8e3e5;--bg:#edf3f3}
*{box-sizing:border-box}body{margin:0;font:15px/1.6 "Segoe UI","Microsoft YaHei",sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:1200px;margin:auto;padding:24px 32px 48px}
header{display:flex;align-items:center;justify-content:space-between;gap:24px;margin-bottom:18px}
.brand{display:flex;align-items:center;gap:10px;font:bold 23px "Segoe UI",sans-serif;letter-spacing:-.7px}
.brand svg{width:36px;height:36px}small,footer{color:var(--muted);font-size:13px}
h1,h2,p{margin:0}h1{font-size:27px;line-height:1.45}h2{font-size:18px}
.hero{position:relative;overflow:hidden;border-radius:17px;color:#fff;background:#102f3c;padding:26px 30px}
.hero>svg{position:absolute;top:0;right:0;width:370px;opacity:.72;pointer-events:none}
.hero>div{position:relative}.hero p{color:#c7e3df;overflow-wrap:anywhere;margin:4px 0 19px}
.metrics{display:flex;flex-wrap:wrap;gap:20px 0}.metrics span{border-left:1px solid #47606a;min-width:120px;flex:0 0 16%;padding-left:26px;color:#d2e0e6}
.metrics span:first-child{border:0;padding-left:0}.metrics b{display:block;font:600 32px/1.2 Consolas,monospace;color:white}
.metrics span:last-child b{color:#ffca84}.metrics span:nth-child(3) b{color:#67dfc8}
aside,article{background:#fff;border:1px solid var(--line);border-radius:14px;margin-top:16px;overflow:hidden}
aside{padding:14px 21px;background:#fff9ee;border-color:#eed6af;color:#713e11}aside.ok{background:#e4f6f0;border-color:#b7dfd0;color:#056653}
aside h2{font-size:16px}aside p{margin-top:6px}aside a{color:inherit;font-weight:700;padding-right:16px}
a{text-underline-offset:3px}article>div:first-child{padding:18px 21px 13px}
.tools, .toolbar{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.toolbar{justify-content:space-between}.tools{margin-top:15px}
button,input,select{font:inherit;border-radius:7px;background:#fff;color:#344f5c;border:1px solid #cbd9dd;padding:6px 14px}
button{cursor:pointer}button:hover{border-color:var(--teal)}button[aria-pressed=true]{background:#12695f;border-color:#12695f;color:#fff}
input{width:min(245px,100%);margin-left:auto}button:focus-visible,input:focus-visible{outline:3px solid #66baa9}
.scroll{overflow:auto}table{width:100%;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums}
td,th{padding:12px 20px;border-top:1px solid #e2ebed;vertical-align:top}
th{font-size:13px;background:#f6f9f9;color:var(--muted);white-space:nowrap}
td{min-width:95px;max-width:340px;overflow-wrap:anywhere}td:first-child{font:bold 16px/1.6 Consolas,monospace}
tbody tr:hover, tr:target{background:#eaf8f4}tr{scroll-margin:100px}td small{display:block;margin-top:3px}
i{font-style:normal;color:var(--muted);font-size:13px}strong{font-weight:600}
em{font-size:13px;display:inline-block;background:#ede7ff;color:#67478a;border-radius:5px;padding:2px 9px;font-style:normal;white-space:nowrap}
.added,.plus{color:#006d5b}.added{background:#dff5ec}.removed,.minus{color:#b43e34}.removed{background:#fbeae6}
.same{color:#405b6b;background:#e6edf4}.moved{color:#894605;background:#fff1cf}
.sub{margin:9px 0 3px;color:#425d69}.money{color:#056653;font-size:17px}footer{padding:16px 2px}
#nothing{padding:20px;text-align:center}tr[hidden],p[hidden]{display:none}
@media(max-width:760px){main{padding:16px 12px}.hero{padding:18px}.hero>svg{display:none}.metrics span{min-width:30%;padding-left:14px}.metrics span:nth-child(4){padding:0;border:0}td,th{padding:10px}input{margin:0;width:100%}header small{display:none}.brand{font-size:20px}h1{font-size:23px}}
@media print{body{background:white;font-size:10pt}main{padding:0}.tools,button,#nothing,#shown,.hero>svg{display:none!important}tr[hidden]{display:table-row!important}.hero,.hero p,.metrics span,.metrics span b,.metrics span:last-child b,.metrics span:nth-child(3) b{background:white;color:black}.hero{padding:12px 0}.metrics span{min-width:17%}td,th{min-width:0;padding:6px;white-space:normal}tr{break-inside:avoid}article,.scroll{overflow:visible}thead{display:table-header-group}}
"""
JS = """
const rows = [...document.querySelectorAll('#placements tr[data-kind]')];
const query = document.querySelector('#query');
const buttons = [...document.querySelectorAll('button[data-filter]')];
let mode = 'all';
function update() {
  const q = query.value.trim().toUpperCase();
  let count = 0;
  for (const row of rows) {
    const match = mode === 'all' || mode === row.dataset.kind || (mode === 'risk' && row.hasAttribute('data-risk'));
    row.hidden = !match || !row.dataset.match.includes(q);
    if (!row.hidden) count++;
  }
  for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.filter === mode));
  document.querySelector('#shown').textContent = '显示 ' + count + ' / ' + rows.length + ' 个位号';
  document.querySelector('#nothing').hidden = !!count || !rows.length;
}
for (const button of buttons) button.onclick = () => {mode=button.dataset.filter;update()};
query.oninput = update;
document.querySelector('#print').onclick = () => window.print();
for (const a of document.querySelectorAll('aside a')) a.onclick = () => {mode='all';query.value='';update()};
update();
"""
LOGO = """<svg viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="9" fill="#07685e"/>
<path d="M8 9h7l7 9h6M8 27h7l7-9" stroke="#8df6d9" stroke-width="2.6" fill="none"/>
<g fill="#fff"><circle cx="8" cy="9" r="3"/><circle cx="8" cy="27" r="3"/><circle cx="28" cy="18" r="3"/></g></svg>"""
TRACES = """<svg viewBox="0 0 380 218" aria-hidden="true" fill="none" stroke="#31736f" stroke-width="2">
<path d="M380 26H220l-40 40H70M380 51H235l-42 42H88M380 86H259l-55 55H103M380 115H265l-44 44h-62M380 150h-86l-39 39H124"/>
<g stroke="#61cbaf" stroke-width="3"><circle cx="70" cy="66" r="6"/><circle cx="88" cy="93" r="6"/><circle cx="103" cy="141" r="6"/><circle cx="159" cy="159" r="6"/><circle cx="124" cy="189" r="6"/></g></svg>"""


def shell(body):
    digest = b64encode(sha256(JS.encode()).digest()).decode()
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'">
<title>BoardDelta · 改版核对</title><style>{STYLE}</style></head><body>
<main><header><div class="brand">{LOGO}BoardDelta</div><small>嘉立创 EDA　 /　 离线物料核对</small>
<button id="print" type="button">打印完整报告</button></header>{body}
<footer>仅核对物料清单。位号重编或换料需人工确认，未检查布线、焊盘尺寸和电气功能。价格按表内人民币单价估算，不含损耗和运费。</footer></main>
<script type="text/javascript">{JS}</script></body></html>"""
