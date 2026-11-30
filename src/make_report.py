# -*- coding: utf-8 -*-
"""把模板里的图片占位符替换为 base64，输出自包含 HTML 开题报告。

用法：先跑 eda.py 与 baseline.py 生成 outputs/*.png，再执行本脚本。
默认输出到 report/ 目录，可用环境变量 REPORT_DEST 指定其他目录。
"""
import base64
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import OUT_DIR  # noqa: E402

TPL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "report", "report_template.html")
DEST_DIR = os.environ.get("REPORT_DEST", os.path.dirname(TPL))
DEST = os.path.join(DEST_DIR, "开题报告.html")


def main():
    with open(TPL, encoding="utf-8") as f:
        html = f.read()

    def repl(m):
        name = m.group(1)
        path = os.path.join(OUT_DIR, name)
        with open(path, "rb") as img:
            b64 = base64.b64encode(img.read()).decode("ascii")
        print(f"[ok] 内嵌 {name} ({os.path.getsize(path)//1024} KB)")
        return f"data:image/png;base64,{b64}"

    html = re.sub(r"\{\{IMG:([^}]+)\}\}", repl, html)
    os.makedirs(DEST_DIR, exist_ok=True)
    with open(DEST, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[ok] 生成 {DEST}，{os.path.getsize(DEST)//1024} KB")


if __name__ == "__main__":
    main()
