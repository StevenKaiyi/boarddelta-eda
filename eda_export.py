"""Export one BOM from an explicitly named, open JLCEDA Pro project."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from boarddelta import parse


def request_for(name):
    # No project writes, file system access or network calls in the editor.
    return """
const expected = %s;
if (!await eda.dmt_Project.waitForReady()) throw Error("Project not ready");
const current = async () => await eda.dmt_Project.getCurrentProjectInfo();
const p = await current();
if (!p || !p.uuid || p.friendlyName !== expected) throw Error("Wrong project");
const stable = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 20000});
if (!stable.ok) throw Error("Open a schematic and wait for it to settle");
const file = await eda.sch_ManufactureData.getBomFile("BoardDelta", "csv");
if (!file || (await current())?.uuid !== p.uuid) throw Error("Project changed or export failed");
return await file.text();
""" % json.dumps(name, ensure_ascii=True)


def fetch(exe, session, name):
    cmd = [exe, "invoke", "--session", session, "--code-file", "-"]
    run = subprocess.run(cmd, input=request_for(name), capture_output=True,
                         encoding="utf-8", timeout=90, check=False)
    response = json.loads(run.stdout.lstrip("\ufeff"))
    if run.returncode or response.get("ok") is not True:
        raise ValueError("EDA 导出失败，请确认会话、工程名和原理图页。"
                         + str(response.get("error", {}).get("message", "")))
    if not isinstance(response.get("value"), str):
        raise ValueError("未收到物料清单文本")
    return response["value"]


def save(data, target):
    if target.suffix.lower() not in {".tsv", ".csv"}:
        raise ValueError("导出文件名需以 .tsv 或 .csv 结尾")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as td:
        check = Path(td) / "check.tsv"
        check.write_bytes(data.encode("utf-8-sig"))
        count = len(parse(check))
        # Exclusive creation keeps a previous snapshot intact even on retries.
        with target.open("xb") as out:
            out.write(check.read_bytes())
        return count


def main():
    p = argparse.ArgumentParser(description="从已打开的嘉立创 EDA 专业版工程只读导出 BOM")
    p.add_argument("--session", required=True, help="从 session list 确认的会话 ID")
    p.add_argument("--project", required=True, help="工程显示名，必须完全匹配")
    p.add_argument("--exe", default="lceda-pro", help="嘉立创 EDA 专业版可执行文件路径")
    p.add_argument("out", type=Path, help="新的 .tsv 或 .csv 文件路径")
    args = p.parse_args()
    try:
        if os.path.lexists(args.out):
            raise ValueError("目标已存在，请另取文件名")
        n = save(fetch(args.exe, args.session, args.project), args.out)
        print(f"已保存 {n} 个位号到 {args.out}")
        return 0
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
