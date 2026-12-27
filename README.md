# BoardDelta · 改版前后，逐位号核对用料

为嘉立创 EDA 专业版设计的本地 BOM 比较工具。目标是让改板人能回答三个问题：哪些实物变了，哪些料号缺失，采购数量差多少？

同一颗电阻在旧表中可能与十几颗共用一行。先将合并位号展开，再逐位对齐，才看得出其中某一颗被换封装、调阻值或删掉。报告需要保留原始行号，遇到重复位号或数量冲突时给出可定位的错误。

## 五分钟试用

准备 Python 3.10 或更高版本，在本仓库根目录打开终端。CSV、TSV 和报告生成只依赖标准库。读取 XLSX 需另装 `python -m pip install openpyxl`，使用活动工作表，公式请先转为值。

```sh
python boarddelta.py examples/before.csv examples/after.csv --html out/review.html --json out/review.json
python -m unittest -v
```

用浏览器打开 `out/review.html`，从「待核对」找到位号，再看新旧行号、参数、封装和采购数量。页面不加载网络资源，可用浏览器打印。未指定输出选项时，终端直接打印 JSON。两个输出必须与输入分开，已有同名报告会更新。

## 目标验收表

| 场景 | 可直接运行的命令 | 预期结果及本机验收 |
| --- | --- | --- |
| 排序与合并 | `python boarddelta.py examples/before.csv examples/merged.csv --check` | 6 个位号不变，采购无差异，返回 0。通过 |
| 换料、增删和不装配 | `python boarddelta.py examples/before.csv examples/after.csv --check` | 增 1、删 1、改 2、不变 3。提示 R2 换封装和 C2 缺料号，D1 不再装配。单板成本减少 0.16 元，返回 1。通过 |
| 重复位号 | `python boarddelta.py examples/before.csv examples/invalid.csv` | 第 3 行 R1 与第 2 行重复，返回 2。通过 |
| 数量、单价、装配标记冲突 | `python -m unittest test_boarddelta.TestBoardDelta.test_bad_data` | 拒绝数量不符、未知装配标记、负数或非有限价格及无效区间。通过 |
| 真实导出 | 见下节 | 专业版 4.1.128 本地测试工程从 5 个位号增至 6 个。检测到新增 C2、修改 R2、4 个不变。通过 |

## 接入嘉立创 EDA 专业版

在专业版打开目标工程和原理图页，保存并等待同步。先确认命令行与客户端相匹配，再用 `session list` 确认这个窗口的会话 ID。将下方 SESSION_ID 与 PROJECT_NAME 替换为自己的会话 ID 和工程显示名。找不到命令时，可向导出脚本添加 `--exe "专业版可执行文件完整路径"`。

```sh
lceda-pro doctor
lceda-pro session list
python eda_export.py --session SESSION_ID --project "PROJECT_NAME" out/revA.tsv
```

在测试工程完成改版并保存后运行第二组命令。若重新打开了窗口，先重新确认会话。

```sh
python eda_export.py --session SESSION_ID --project "PROJECT_NAME" out/revB.tsv
python boarddelta.py out/revA.tsv out/revB.tsv --html out/actual.html
```

导出脚本通过官方 CLI 的 `invoke` 核对工程名、等待原理图一致、调用 `getBomFile` 并再次核对工程 ID。导出为空、选错工程或快照文件已经存在时，脚本停止。它不会改图、下单或上传数据。也可以在软件里手动导出两份 BOM，跳过导出脚本。

验证时使用专门新建的本地样例，未布线。旧表将 R1、R2 两个 10 kΩ 电阻合并。新版将 R2 改为 2.2 kΩ，并从 R0603 换到 R0402，另新增与 C1 同规格的 C2。比对正确还原两项变化，并在新版第 4 行提示检查 R2 的焊盘。示例目录只放合成数据。

## 输入与边界

- 位号必填，支持 `R1,R2`、`R01-R03`、`R1~3` 等格式。数量列若存在且非空，必须等于展开位号数。表头放在前 24 行。文本支持 UTF-8、带 BOM 的 UTF-16 和 GB18030。
- 支持中英文位号、参数、注释、封装、供应商料号、制造商料号、装配状态和单价。只比较识别到的字段。未指定装配状态时默认装配。重编号按增删处理，不能自动识别为同一元件。
- 采购数量按已装配且有供应商料号的器件汇总。金额采用表内人民币单价，任一已装器件缺单价时整板差额为空。软件不查询实时库存、阶梯价或运费。
- `--check` 使有待复核项的比较返回 1。正常返回 0，输入或导出失败返回 2。报告不能替代电气检查、焊盘确认或实际采购复核。

开发和测试使用 Codex 辅助。MIT 许可。

#嘉立创EDA AI生态热身赛
