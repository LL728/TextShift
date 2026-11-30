# -*- coding: utf-8 -*-
"""数据探索：标签分布、标题长度分布，输出图表与统计摘要。"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PROC_DIR, OUT_DIR  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

SRC_ORDER = ["人民网", "新浪新闻", "哔哩哔哩"]
COLORS = ["#3b6ea5", "#d98324", "#4c9f70", "#a4508b",
          "#7f8c8d", "#c0392b", "#16a085", "#8e44ad"]


def fig_label_dist(df):
    tab = pd.crosstab(df["label"], df["source"]).reindex(columns=SRC_ORDER).fillna(0)
    tab = tab.loc[tab.sum(axis=1).sort_values(ascending=False).index]
    ax = tab.plot(kind="bar", stacked=True, figsize=(9, 4.6),
                  color=["#3b6ea5", "#d98324", "#4c9f70"], width=0.62)
    ax.set_xlabel("统一主题标签")
    ax.set_ylabel("样本数")
    ax.set_title("各来源在不同主题上的样本分布（n=%d）" % len(df))
    ax.legend(title="数据来源", frameon=False)
    for i, v in enumerate(tab.sum(axis=1)):
        ax.text(i, v + 8, str(int(v)), ha="center", fontsize=9, color="#333")
    plt.xticks(rotation=0)
    plt.tight_layout()
    p = os.path.join(OUT_DIR, "fig_label_dist.png")
    plt.savefig(p, dpi=160)
    plt.close()
    return p


def fig_length(df):
    fig, ax = plt.subplots(figsize=(8, 4))
    bins = range(0, 62, 4)
    for i, s in enumerate(SRC_ORDER):
        ax.hist(df.loc[df["source"] == s, "n_chars"], bins=bins, alpha=0.55,
                label=s, color=["#3b6ea5", "#d98324", "#4c9f70"][i])
    ax.set_xlabel("标题字符数")
    ax.set_ylabel("样本数")
    ax.set_title("三个来源的标题长度分布")
    ax.legend(frameon=False)
    plt.tight_layout()
    p = os.path.join(OUT_DIR, "fig_length.png")
    plt.savefig(p, dpi=160)
    plt.close()
    return p


def main():
    df = pd.read_csv(os.path.join(PROC_DIR, "dataset.csv"), encoding="utf-8-sig")
    p1 = fig_label_dist(df)
    p2 = fig_length(df)
    print("[ok]", p1, p2)

    stats = {
        "总样本": int(len(df)),
        "来源样本": df["source"].value_counts().to_dict(),
        "类别数": int(df["label"].nunique()),
        "类别样本": df["label"].value_counts().to_dict(),
        "长度均值_按来源": df.groupby("source")["n_chars"].mean().round(2).to_dict(),
        "重复标题数": int(df["title"].duplicated().sum()),
        "缺失发布日期": int(df["publish_date"].isna().sum()),
    }
    with open(os.path.join(OUT_DIR, "eda_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
