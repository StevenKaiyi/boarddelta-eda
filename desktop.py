"""Offline file chooser for BoardDelta. Python + Tk, no web server."""
from datetime import datetime
import json
from pathlib import Path
import tempfile
import webbrowser

from boarddelta import parse, compare
from report import render


def review(a, b, boards, directory):
    a, b = Path(a), Path(b)
    if not a.is_file() or not b.is_file():
        raise ValueError("请分别选择两个已有的物料清单文件。")
    if a.samefile(b):
        raise ValueError("新旧两份清单指向同一个文件，请重新选择。")
    result = compare(parse(a), parse(b), boards)
    html = render(result, a.name, b.name)
    out = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("BoardDelta-%Y%m%d-%H%M%S-"),
                                dir=directory)).resolve()
    (out / "review.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    path = out / "review.html"
    path.write_text(html, encoding="utf-8")
    return path, len(result["risks"])


def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    root = tk.Tk()
    root.title("BoardDelta  ·  本地物料核对")
    root.configure(bg="#f2f6f6")
    root.minsize(670, 388)
    root.columnconfigure(1, weight=1)
    root.option_add("*Font", ("Microsoft YaHei UI", 10))
    ttk.Style(root).configure("TButton", padding=(9, 4), font=("Microsoft YaHei UI", 10))

    def label(text, n):
        tk.Label(root, text=text, bg="#f2f6f6", fg="#274957").grid(row=n, column=0, padx=18, sticky="w")

    tk.Label(root, text="BoardDelta     /     物料改版核对", font=("Microsoft YaHei UI", 16, "bold"),
             bg="#123341", fg="white", anchor="w", padx=20, pady=16).grid(row=0, column=0, columnspan=3, sticky="ew")
    values = [tk.StringVar() for _ in range(3)]
    values[2].set(str(Path.home()))
    def choose(n):
        if n == 2:
            path = filedialog.askdirectory(mustexist=True, title="报告保存位置")
        else:
            path = filedialog.askopenfilename(title=["选择旧版", "选择新版"][n],
                filetypes=[("BOM", "*.csv *.tsv *.xlsx *.txt")])
        if path:
            values[n].set(path)

    for n, name in enumerate(("旧版清单", "新版清单", "保存位置")):
        label(name, n+1)
        ttk.Entry(root, textvariable=values[n], width=51).grid(row=n+1, column=1, sticky="ew", pady=11)
        ttk.Button(root, text="选择", command=lambda n=n: choose(n)).grid(row=n+1, column=2, padx=18)
    label("计划板数", 4)
    count = tk.StringVar(value="100")
    ttk.Entry(root, textvariable=count, width=13).grid(row=4, column=1, sticky="w", pady=10)

    def example():
        for var, name in zip(values, ("swap-a.csv", "swap-b.csv")):
            var.set(str(Path(__file__).resolve().parent / "examples" / name))
        note.set("示例已载入。核对后请查看 R1 和 R2 的料号去向。")

    def run():
        try:
            if not count.get().strip().isdecimal():
                raise ValueError("请输入 1 到 1000000 之间的整数板数。")
            if not values[2].get() or not Path(values[2].get()).is_dir():
                raise ValueError("请选择存在的保存目录。")
            page, n = review(values[0].get(), values[1].get(), int(count.get()), values[2].get())
        except (OSError, ValueError) as exc:
            messagebox.showerror("请核对输入", str(exc))
            return
        note.set(f"待核对 {n} 项。已保存至 {page.parent}")
        webbrowser.open(page.as_uri())

    ttk.Button(root, text="载入互换样例", command=example).grid(row=5, column=1, sticky="w", pady=9)
    tk.Button(root, text="生成报告并打开", bg="#006f63", fg="white", relief="flat",
              padx=14, pady=7, command=run).grid(row=5, column=1, columnspan=2, padx=18, sticky="e")
    note = tk.StringVar(value="支持 CSV、TSV 和 XLSX。每次新建一个报告目录，不改动原始清单。")
    tk.Label(root, textvariable=note, fg="#405d69", bg="#f2f6f6", wraplength=626,
             justify="left").grid(row=6, columnspan=3, sticky="w", padx=18, pady=9)
    root.mainloop()


if __name__ == "__main__":
    main()
