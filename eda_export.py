"""Export one BOM from an explicitly named, open JLCEDA Pro project."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from boarddelta import parse


def request_for(name, page=None, single_page=False):
    # No project writes, file system access or network calls in the editor.
    return """
const expected = %s;
const current = async () => await eda.dmt_Project.getCurrentProjectInfo();
const ready = await eda.dmt_Project.waitForReady(undefined, 12000);
const p = await current();
if (p?.uuid && p.friendlyName !== expected) throw Error("Wrong project");
if (!ready || !p?.uuid) return {waitingForProject: true};
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
if (!Array.isArray(pages) || !pages.length) throw Error("未找到原理图页");
const requested = %s;
let doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (requested !== null || %s) {
    const matches = requested === null ? pages : pages.filter(page => page.name === requested);
    if (matches.length !== 1) throw Error("请用 --page 指定唯一的原理图页名");
    const target = matches[0].uuid;
    const tab = await eda.dmt_EditorControl.openDocument(target);
    if (!tab || !await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000))
        throw Error("原理图页未就绪");
    doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
    if (!doc || doc.uuid !== target) throw Error("未能定位所选图页");
}
if (!doc || !pages.some(page => page.uuid === doc.uuid))
    throw Error("未选中原理图页，请先打开原理图，或使用 --page 或 --single-page");
const stable = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 20000});
if (!stable.ok) throw Error("Open a schematic and wait for it to settle");
const file = await eda.sch_ManufactureData.getBomFile("BoardDelta", "csv");
if (!file) throw Error("未返回 BOM，请确认图页有器件且已保存");
if ((await current())?.uuid !== p.uuid ||
    (await eda.dmt_SelectControl.getCurrentDocumentInfo())?.uuid !== doc.uuid)
    throw Error("导出期间工程或图页已切换，已丢弃结果");
return await file.text();
""" % (json.dumps(name), json.dumps(page), json.dumps(single_page))


def fetch(exe, session, name, page=None, single_page=False):
    cmd = [exe, "invoke", "--session", session, "--timeout", "80000", "--code-file", "-"]
    # Re-enter the editor after it binds a fresh session to a project.
    # Retry only an explicit pre-export sentinel, never a failed export.
    for _ in range(6):
        run = subprocess.run(cmd, input=request_for(name, page, single_page), capture_output=True,
                             encoding="utf-8", timeout=90, check=False)
        response = json.loads(run.stdout.lstrip("\ufeff"))
        if run.returncode or response.get("ok") is not True:
            raise ValueError("EDA 导出失败，请确认会话、工程名和原理图页。"
                             + str(response.get("error", {}).get("message", "")))
        if response.get("value") != {"waitingForProject": True}:
            break
    else:
        raise ValueError("工程尚未就绪，未执行导出")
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
    selection = p.add_mutually_exclusive_group()
    selection.add_argument("--single-page", action="store_true", help="仅当工程只有一页原理图时打开该页")
    selection.add_argument("--page", help="在所选会话打开指定的唯一原理图页")
    p.add_argument("--exe", default="lceda-pro", help="嘉立创 EDA 专业版可执行文件路径")
    p.add_argument("out", type=Path, help="新的 .tsv 或 .csv 文件路径")
    args = p.parse_args()
    try:
        if os.path.lexists(args.out):
            raise ValueError("目标已存在，请另取文件名")
        n = save(fetch(args.exe, args.session, args.project, args.page, args.single_page), args.out)
        print(f"已保存 {n} 个位号到 {args.out}")
        return 0
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
