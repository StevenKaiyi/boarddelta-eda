# BoardDelta · 改版前后，逐位号核对用料

R1 和 R2 的阻值对调，采购数量和总价都没变。只按料号汇总时容易漏掉这次修改。BoardDelta 从嘉立创 EDA 专业版导出的两份 BOM 中，还原每个位号的用料，指出改了哪一颗、原表在哪一行、每种料号的装配位置如何变化。

[看 72 秒演示](https://stevenkaiyi.github.io/boarddelta-eda/) · [直接下载视频](docs/demo.mp4) · [位号互换样例](examples/swap-a.csv)

## 五分钟试用

准备 Python 3.10 或更高版本，在本仓库根目录打开终端。CSV、TSV 和报告生成只依赖标准库。读取 XLSX 需另装 `python -m pip install openpyxl`，使用活动工作表，公式请先转为值。

**Windows 桌面入口**　解压仓库，双击 `BoardDelta.cmd`。需要命令行可用的 Python 和 Tk。点「载入互换样例」，选择报告保存目录，点「生成报告并打开」。本机生成的 HTML 和 JSON 各存一份，重复运行会新建目录。也可以在其他系统执行 `python desktop.py`。

**命令行入口**　第一条命令生成报告。第二条演示换位预警，退出码 1 表示找到了待核对项，仍会生成报告。

```sh
python boarddelta.py examples/before.csv examples/after.csv --html out/review.html --json out/review.json
python boarddelta.py examples/swap-a.csv examples/swap-b.csv --boards 100 --html out/swap.html --check
python -m unittest -v
```

用浏览器打开 `out/review.html`，从「待核对」找到位号，再看新旧行号、参数、封装和采购数量。页面不加载网络资源，可用浏览器打印。未指定输出选项时，终端直接打印 JSON。两个输出必须与输入分开，已有同名报告会更新。

在 `out/swap.html` 里点 R2，或搜索 `DEMO-A`。下方的用量表保留所有发生位号迁移的料号。试着把筛选切到「新增」，再点「打印完整报告」查看全表。搜索只影响位号明细，批量汇总始终包含全板。

## 目标验收表

| 场景 | 可直接运行的命令 | 预期结果及本机验收 |
| --- | --- | --- |
| 料号位置互换 | `python boarddelta.py examples/swap-a.csv examples/swap-b.csv --boards 100 --check` | R1、R2 需复核，两种料号的总量不变。100 块板的总价差为 0 元，返回 1。通过 |
| 批量核对 | `python boarddelta.py examples/before.csv examples/after.csv --boards 100 --json out/batch.json` | C-DEMO-003 少 100 颗，C2 缺供应商编号，表内总价差为 −16.00 元。通过 |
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

无头会话可能还没有选中图页。下面的命令只在原理图恰好一页时打开该页。多页可把 `--single-page` 改为 `--page "P1"` 并填入实际唯一图页名。图页用于定位原理图上下文，BOM 导出范围由专业版决定。两种选项都会改变当前打开的图页，省略它们时只读已选中的原理图页。导出时请勿切换图页或继续改图。

```sh
python eda_export.py --session SESSION_ID --project "PROJECT_NAME" --single-page out/snapshot.tsv
```

验证时使用专门新建的本地样例，未布线。旧表将 R1、R2 两个 10 kΩ 电阻合并。新版将 R2 改为 2.2 kΩ，并从 R0603 换到 R0402，另新增与 C1 同规格的 C2。比对正确还原两项变化，并在新版第 4 行提示检查 R2 的焊盘。示例目录只放合成数据。

## 输入与边界

- 位号必填，支持 `R1,R2`、`R01-R03`、`R1~3` 等格式。数量列若存在且非空，必须等于展开位号数。表头放在前 24 行。文本支持 UTF-8、带 BOM 的 UTF-16 和 GB18030。
- 支持中英文位号、参数、注释、封装、供应商料号、制造商料号、装配状态和单价。只比较识别到的字段。未指定装配状态时默认装配。重编号按增删处理，不能自动识别为同一元件。
- 采购数量按已装配且有供应商料号的器件汇总。金额采用表内人民币单价，任一已装器件缺单价时整板差额为空。软件不查询实时库存、阶梯价或运费。
- `--boards` 接受 1 到 1,000,000 的整数。命令行默认 1，桌面默认 100。JSON 里的 `purchase_delta` 是单板净变化，`batch` 是按相同板数换算的结果，`trace` 保留移出和移入，`missing_codes` 列出未纳入料号用量的位号。
- 同一供应商料号对应多个非空封装或制造商料号时提示复核。料号总数相同却换了位置也会提示，正常重编号仍需要人工判断。请统一两份表里的字段及供应商编码体系。
- `--check` 使有待复核项的比较返回 1。正常返回 0，输入或导出失败返回 2。报告不能替代电气检查、焊盘确认或实际采购复核。

## 开发与复核记录

- 2026-12-27 在立项通过前完成 CLI 试用和首个原型，含初版位号比较、导出、静态报告和 11 项测试。历史记录完整保留。
- 2026-12-28 收到立项通过通知后，增加零净变化追踪、批量用量、冲突检查、冷启动图页选择、桌面入口和可筛选报告。Windows 与嘉立创 EDA 专业版 4.1.128 半离线模式实测，重新导出的新版 6 个位号与前次一致。测试工程仅用于物料导出，未制板。仓库的演示文件只展示必要片段，测试输入均为合成数据。

开发和测试使用 Codex 辅助。工具运行时不调用模型，离线比对无需账号或 API 密钥。MIT 许可。

#嘉立创EDA AI生态热身赛
