"""Compare two exported, local BOMs at placement granularity."""
from __future__ import annotations
import argparse, csv, io, json, re, sys
from collections import Counter, defaultdict
from zipfile import BadZipFile
from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ALIASES = {
    "ref": "位号|器件位号|designator|designators|ref|reference|refdes|references",
    "qty": "数量|qty|quantity|count",
    "value": "值|value|name|名称|器件名称|参数|规格",
    "comment": "comment|注释|备注",
    "footprint": "封装|封装名称|footprint|package",
    "part": "供应商编号|供应商料号|物料编号|物料编码|立创编号|立创商城编号|lcsc part|lcsc part #|lcsc|supplier part|supplier part number|supplier part #",
    "mpn": "制造商编号|制造商料号|厂商编号|manufacturer part|manufacturer part number|mpn",
    "price": "单价|单价(元)|unit price|unit price(cny)|price",
    "fit": "贴片|是否贴片|是否装配|装配|装配状态|mount|fit|assemble|solder",
    "dnp": "dnp|dnf|不贴片|不装配",
}
def norm(s):
    return re.sub(r"[\s_]+","",str(s).strip().casefold())

def rows(path):
    if path.suffix.lower()==".xlsx":
        try:
            import openpyxl
        except ImportError:
            raise ValueError("读取 xlsx 需要 openpyxl，或先将工作表导出为 CSV")
        wb=openpyxl.load_workbook(path, read_only=True, data_only=False)
        try:
            for i, cells in enumerate(wb.active.iter_rows(), 1):
                if any(c.data_type in ("f", "e") for c in cells):
                    raise ValueError(f"工作表第 {i} 行包含公式或错误值，请先转为有效值")
                yield [str(c.value).strip() if c.value is not None else "" for c in cells]
        finally:
            wb.close()
        return
    if path.suffix.lower() not in (".csv",".tsv",".txt"):
        raise ValueError("支持 CSV、TSV 和 XLSX，请先从 EDA 导出 BOM")
    raw=path.read_bytes()
    if raw.startswith((b"\xff\xfe",b"\xfe\xff")):
        data=raw.decode("utf-16")
    else:
        try:
            data=raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            data=raw.decode("gb18030")
    best=None
    for sep in (",","\t",";"):
        trial=list(csv.reader(io.StringIO(data), delimiter=sep))
        if any(any(norm(v) in {norm(a) for a in ALIASES["ref"].split("|")} for v in r)
               and len(r)>1 for r in trial[:24]):
            best=trial
            break
    if best is None:
        raise ValueError("前 24 行未找到位号列或分隔符异常")
    for row in best:
        yield [x.strip() for x in row]

@dataclass(frozen=True)
class Part:
    line:int
    value:str
    comment:str
    footprint:str
    part:str
    mpn:str
    fit:bool
    price:str

def positions(s):
    for x in re.split(r"[,;，、；\s]+",s.strip().upper()):
        if not x:
            continue
        m=re.fullmatch(r"([A-Z_]+)(\d+)[~\-–至]([A-Z_]*)(\d+)", x)
        if m:
            p,a,q,b=m.groups()
            if (q and p!=q) or not 0<=int(b)-int(a)<=5000:
                raise ValueError("位号范围异常 "+x)
            w=len(a) if a.startswith("0") else 0
            for i in range(int(a),int(b)+1):
                yield p+str(i).zfill(w)
        elif re.match(r"^[A-Z_][\w.+:/-]*$",x) and re.search(r"\d",x):
            yield x
        else:
            raise ValueError("无法识别位号 "+x)

def parse_fit(v,negative):
    val=norm(v)
    if not val:
        return True
    if val in ("yes","y","1","true","是","装配","贴片","焊接","已装","solder","mounted","fit"):
        return not negative
    if val in ("no","n","0","false","否","不装配","不贴片","不焊接","不贴","未装","空贴","nc","dnp","dnf","dnis","notmounted"):
        return False if val in ("dnp","dnf","dnis","nc") else negative
    raise ValueError("装配标记不明确 "+v)

def parse(path):
    path=Path(path)
    result={}
    columns={}
    try:
        for line,r in enumerate(rows(path),1):
            if not any(r):
                continue
            if not columns:
                hdr=list(map(norm,r))
                cols={k:next((hdr.index(norm(a)) for a in aliases.split("|") if norm(a) in hdr),None)
                      for k,aliases in ALIASES.items()}
                if line > 24:
                    raise ValueError("前 24 行未找到有效的 BOM 表头")
                if cols["ref"] is None:
                    continue
                if not any(cols[x] is not None for x in ("value","comment","footprint","part","mpn")):
                    raise ValueError("缺少有效的 BOM 表头")
                for key in ("ref", "part", "qty", "fit", "dnp", "price", "footprint"):
                    names = {norm(x) for x in ALIASES[key].split("|")}
                    if sum(h in names for h in hdr) > 1:
                        raise ValueError(f"存在多个{ALIASES[key].split('|')[0]}列，无法确定以哪列为准")
                columns=cols
                continue
            if len(r) > len(hdr) and any(r[len(hdr):]):
                raise ValueError("数据超出表头列数，请检查合并位号是否用引号包裹")
            def get(k):
                i=columns[k]
                return r[i] if i is not None and i<len(r) else ""
            refs=list(positions(get("ref")))
            if not refs:
                raise ValueError("数据行缺少位号")
            if get("qty") and Decimal(get("qty"))!=len(refs):
                raise ValueError(f"数量 {get('qty')} 与位号数 {len(refs)} 不同")
            price=get("price").lstrip("¥￥").strip()
            if price:
                number=Decimal(price)
                if not number.is_finite() or number<0 or number>10**9:
                    raise ValueError("单价异常")
                if number and number.as_tuple().exponent < -12:
                    raise ValueError("单价最多支持 12 位小数")
                price=format(number.normalize(),"f") if number else "0"
            assembly = parse_fit(get("fit"), False)
            dnp_assembly = parse_fit(get("dnp"), True)
            if get("fit") and get("dnp") and assembly != dnp_assembly:
                raise ValueError("装配与 DNP 两列相互冲突")
            fit = assembly and dnp_assembly
            value=get("value") or get("comment")
            comment=get("comment") if get("comment")!=value else ""
            item=Part(line,value,comment,get("footprint"),get("part").upper(),get("mpn"),fit,price)
            for ref in refs:
                if ref in result:
                    raise ValueError(f"位号 {ref} 重复，首次出现于第 {result[ref].line} 行")
                result[ref]=item
    except (ValueError,InvalidOperation,csv.Error,BadZipFile) as e:
        raise ValueError(f"{path.name} 第 {locals().get('line',1)} 行：{e}") from e
    if not result:
        raise ValueError(f"{path.name} 缺少可比较的器件")
    return result

def quote(parts):
    active=[v for v in parts.values() if v.fit]
    if not active or all(v.price for v in active):
        return format(sum((Decimal(v.price) for v in active),Decimal(0)),"f")
    return None

def natural(ref):
    return tuple((1,int(s)) if s.isdigit() else (0,s) for s in re.split(r"(\d+)",ref))


def allocation(items):
    groups = defaultdict(set)
    for ref, p in items.items():
        if p.fit and p.part:
            groups[p.part].add(ref)
    return groups


def trace_parts(old, new):
    """Keep movements even when they cancel in the purchasing totals."""
    before, after = allocation(old), allocation(new)
    trace = []
    for part in sorted(before.keys() | after.keys(), key=natural):
        a, b = before[part], after[part]
        if a != b:
            trace.append(dict(part=part, before=len(a), after=len(b), delta=len(b)-len(a),
                              lost=sorted(a-b, key=natural), gained=sorted(b-a, key=natural)))
    return trace


def compare(old,new,boards=1):
    if type(boards) is not int or not 1 <= boards <= 1000000:
        raise ValueError("板数须为 1 到 1000000 的整数")
    changes=[]
    counts=Counter()
    risks=[]
    unchanged_risks=[]
    trace = trace_parts(old, new)
    moved = {ref for node in trace if not node["delta"] for ref in node["gained"]}
    # A supplier code pointing to different packages/MPNs needs human review.
    conflicts = {}
    for part, refs in allocation(new).items():
        for attr, name in (("footprint", "封装"), ("mpn", "制造商料号")):
            if len({getattr(new[r], attr).strip() for r in refs if getattr(new[r], attr)}) > 1:
                conflicts.setdefault(part, []).append(name)
    for ref in sorted(old.keys()|new.keys(),key=natural):
        a,b=old.get(ref),new.get(ref)
        if a and b:
            fields=[k for k in ("value","comment","footprint","part","mpn","fit","price") if getattr(a,k)!=getattr(b,k)]
            kind="changed" if fields else "same"
        else:
            kind="added" if b else "removed"
            fields=[]
        counts[kind]+=1
        n_risks=len(risks)
        if b and b.fit and not b.part:
            risks.append(dict(ref=ref,line=b.line,reason="缺供应商料号"))
        if b and b.fit and not b.footprint:
            risks.append(dict(ref=ref,line=b.line,reason="缺封装"))
        if "footprint" in fields and b.fit:
            risks.append(dict(ref=ref,line=b.line,reason="封装有变化，核对焊盘"))
        if ref in moved:
            risks.append(dict(ref=ref, line=b.line, reason=f"{b.part} 总量未变，核对位号迁移"))
        if b and b.fit and b.part in conflicts:
            risks.append(dict(ref=ref, line=b.line, reason=f"{b.part} 对应多个{'、'.join(conflicts[b.part])}，核对料号"))
        if kind!="same":
            changes.append(dict(ref=ref,kind=kind,fields=fields,old=asdict(a) if a else None,new=asdict(b) if b else None))
        elif len(risks)>n_risks:
            unchanged_risks.append(dict(ref=ref,kind=kind,fields=[],old=asdict(a),new=asdict(b)))
    deltas={x["part"]:x["delta"] for x in trace if x["delta"]}
    before,after=quote(old),quote(new)
    cost=format(Decimal(after)-Decimal(before),"f") if before is not None and after is not None else None
    missing = lambda parts: sorted((r for r,p in parts.items() if p.fit and not p.part),key=natural)
    return dict(counts={k:counts[k] for k in ("added","removed","changed","same")},
                changes=changes,risks=risks,purchase_delta=deltas,
                trace=trace, missing_codes=dict(old=missing(old), new=missing(new)),
                unchanged_risks=unchanged_risks,
                batch=dict(boards=boards, purchase_delta={k:v*boards for k,v in deltas.items()},
                           delta_cny=format(Decimal(cost)*boards,"f") if cost is not None else None),
                cost_cny=dict(old=before,new=after,delta=cost))

def main():
    p=argparse.ArgumentParser(description="按位号比较两份嘉立创 EDA BOM")
    p.add_argument("before",type=Path)
    p.add_argument("after",type=Path)
    p.add_argument("--json",type=Path,help="保存 JSON 报告")
    p.add_argument("--html",type=Path,help="保存可离线查看的 HTML 报告")
    p.add_argument("--check",action="store_true",help="有待复核风险时返回 1")
    p.add_argument("--boards",type=int,default=1,help="按相同板数换算计划用量，默认 1")
    args=p.parse_args()
    try:
        report=compare(parse(args.before),parse(args.after),args.boards)
        raw=json.dumps(report,ensure_ascii=False,indent=2)
        targets=[p for p in (args.json,args.html) if p]
        paths=[args.before,args.after]
        for target in targets:
            if any(target.resolve()==s.resolve() or (target.exists() and s.exists()
                       and target.samefile(s)) for s in paths):
                raise ValueError("输出不能覆盖输入，且两个输出不能相同")
            paths.append(target)
        for target in targets:
            target.parent.mkdir(parents=True,exist_ok=True)
        if args.html:
            from report import render
            args.html.write_text(render(report,args.before.name,args.after.name),encoding="utf-8")
        if args.json:
            args.json.write_text(raw+"\n",encoding="utf-8")
        if not targets:
            print(raw)
        else:
            c=report["counts"]
            print(f"新增 {c['added']}  移除 {c['removed']}  修改 {c['changed']}  不变 {c['same']}  待核对 {len(report['risks'])}")
        return 1 if args.check and report["risks"] else 0
    except (OSError,ValueError) as e:
        print(str(e),file=sys.stderr)
        return 2

if __name__=="__main__":
    sys.exit(main())
