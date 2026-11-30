# -*- coding: utf-8 -*-
"""把三个原始采集文件合并为统一标注数据集。

标签口径（8 类）：
  时政 / 国际 / 经济 / 体育 / 娱乐 / 科技 / 教育 / 社会
映射说明见 LABEL_MAP；B 站分区按内容语义并入 娱乐 / 科技 / 体育 / 社会。
"""
import html
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW_DIR, PROC_DIR  # noqa: E402

# (来源, 原始频道) -> 统一标签
LABEL_MAP = {
    ("人民网", "时政"): "时政",
    ("人民网", "国际"): "国际",
    ("人民网", "经济"): "经济",
    ("人民网", "体育"): "体育",
    ("人民网", "娱乐"): "娱乐",
    ("人民网", "科技"): "科技",
    ("人民网", "教育"): "教育",
    ("人民网", "社会"): "社会",
    ("人民网", "文化"): "娱乐",   # 文化演出/文娱报道，并入娱乐
    ("人民网", "健康"): "社会",   # 民生健康，并入社会
    ("新浪新闻", "国内"): "时政",
    ("新浪新闻", "国际"): "国际",
    ("新浪新闻", "财经"): "经济",
    ("新浪新闻", "体育"): "体育",
    ("新浪新闻", "娱乐"): "娱乐",
    ("哔哩哔哩", "音乐"): "娱乐",
    ("哔哩哔哩", "娱乐"): "娱乐",
    ("哔哩哔哩", "电影"): "娱乐",
    ("哔哩哔哩", "舞蹈"): "娱乐",
    ("哔哩哔哩", "游戏"): "娱乐",
    ("哔哩哔哩", "科技"): "科技",
    ("哔哩哔哩", "知识"): "科技",
    ("哔哩哔哩", "运动"): "体育",
    ("哔哩哔哩", "生活"): "社会",
    ("哔哩哔哩", "美食"): "社会",
}

FILES = ["people_raw.csv", "sina_raw.csv", "bilibili_raw.csv"]
WANGWEN = re.compile(r"[\u4e00-\u9fa5]")  # 是否含中文


def clean_title(t):
    """去 HTML 实体、多余空白和首尾符号。"""
    t = html.unescape(str(t))
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = t.strip("\u200b\u3000 ")
    return t


def load_raw():
    frames = []
    for f in FILES:
        p = os.path.join(RAW_DIR, f)
        if not os.path.exists(p):
            print(f"[warn] 缺少 {p}")
            continue
        df = pd.read_csv(p, encoding="utf-8-sig", dtype=str).fillna("")
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def main():
    df = load_raw()
    print("原始合计", len(df))

    df["label"] = [LABEL_MAP.get((s, c), "") for s, c in zip(df["source"], df["channel"])]
    df = df[df["label"] != ""].copy()
    df["title"] = df["title"].map(clean_title)
    df["n_chars"] = df["title"].str.len()

    # 过滤：长度 4-60 字、含中文、去重
    df = df[(df["n_chars"] >= 4) & (df["n_chars"] <= 60)]
    df = df[df["title"].map(lambda x: bool(WANGWEN.search(x)))]
    # 统一时间窗：三个来源存档起止时间差异很大（见报告"数据问题"一节），
    # 本版保留完整样本以维持类别覆盖，正式采集阶段再按日增量对齐时间窗。
    df["publish_date"] = df["publish_date"].fillna("")
    before = len(df)
    df = df.drop_duplicates(subset=["title"]).reset_index(drop=True)
    print(f"去重删除 {before - len(df)} 条，剩余 {len(df)} 条")

    df = df[["source", "channel", "label", "title", "n_chars", "publish_date", "url"]]
    os.makedirs(PROC_DIR, exist_ok=True)
    out = os.path.join(PROC_DIR, "dataset.csv")
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"[ok] {out}")

    print("\n按来源 × 标签：")
    print(pd.crosstab(df["source"], df["label"]))
    print("\n字符长度：", df["n_chars"].describe().round(2).to_dict())


if __name__ == "__main__":
    main()

