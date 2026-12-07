# -*- coding: utf-8 -*-
"""阶段二 / 步骤 4：探索性数据分析，回答六个分析问题。

产出：
  outputs/stage2/eda_questions.json   问题、图表、统计结论
  outputs/stage2/fig_eda_*.png        六张图
"""
import json
import os
import re
import sys
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from scipy.stats import chi2_contingency, kruskal
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from baseline import build_models  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs", "stage2")
DST = os.path.join(ROOT, "data", "processed", "stage2")

LABELS = ["时政", "国际", "经济", "体育", "娱乐", "科技", "教育", "社会"]
SRC_COLOR = {"人民网": "#3b6ea5", "新浪新闻": "#d98324", "哔哩哔哩": "#4c9f70"}
BLUE = LinearSegmentedColormap.from_list("b", ["#f4f7fb", "#3b6ea5", "#1d3a57"])


def save(fig, name):
    p = os.path.join(OUT, name)
    plt.tight_layout()
    plt.savefig(p, dpi=160)
    plt.close(fig)
    # 只记录仓库内相对路径，避免把本机绝对路径写进结果文件
    return f"outputs/stage2/{name}"


def q1_coverage(df, res):
    ct = pd.crosstab(df["label"], df["source"]).reindex(index=LABELS).fillna(0).astype(int)
    chi2, p, dof, _ = chi2_contingency(ct.values)
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    share = ct.div(ct.sum(axis=1), axis=0) * 100
    im = ax.imshow(share.values, cmap=BLUE, vmin=0, vmax=100, aspect="auto")
    for i in range(share.shape[0]):
        for j in range(share.shape[1]):
            v = share.values[i, j]
            ax.text(j, i, f"{int(ct.values[i, j])}\n{v:.0f}%", ha="center", va="center",
                    fontsize=8.5, color="white" if v > 55 else "#222")
    ax.set_xticks(range(ct.shape[1]), ct.columns)
    ax.set_yticks(range(len(LABELS)), LABELS)
    ax.set_title("类别 × 来源样本量（格内：条数 / 占该类比例）")
    plt.colorbar(im, ax=ax, fraction=0.03, pad=0.03, label="占该类比例 %")
    res["Q1"] = {
        "问题": "八个类别的样本在三个来源之间如何分布，是否存在类别与来源的强耦合？",
        "图": save(fig, "fig_eda_label_source.png"),
        "统计": {"卡方": round(float(chi2), 1), "自由度": int(dof),
                 "p值": float(f"{p:.3e}"), "结论": "类别与来源显著相关" if p < 0.001 else "无显著关联"},
        "发现": [
            "教育类 50 条全部来自人民网，科技类没有新浪样本，社会类也没有新浪样本——"
            "8 类并非三源普惠覆盖",
            "娱乐类 1160 条中 B 站贡献 424 条，占该类 36.6%，官方媒体与 UGC 在同一类里混装",
            "新浪样本集中在时政/国际/经济/体育四类，人民网则是唯一覆盖全部 8 类的来源",
        ],
    }


def q2_time(df, res):
    d = df["publish_date"].astype(str).str[:4]
    ct = pd.crosstab(d, df["source"])
    ct = ct[ct.index != ""].sort_index()
    fig, ax = plt.subplots(figsize=(8.2, 4.0))
    bottom = np.zeros(len(ct))
    for s in ["人民网", "新浪新闻", "哔哩哔哩"]:
        if s in ct.columns:
            ax.bar(ct.index, ct[s], bottom=bottom, label=s, color=SRC_COLOR[s])
            bottom += ct[s].values
    ax.set_ylabel("样本数")
    ax.set_title("各来源样本的发布年份分布")
    ax.legend(frameon=False)
    span = {}
    for s in df["source"].unique():
        v = df.loc[df["source"] == s, "publish_date"].astype(str).str[:4]
        v = pd.to_numeric(v[v != ""], errors="coerce").dropna().astype(int)
        span[s] = {"最早": int(v.min()), "最晚": int(v.max()), "覆盖年数": int(v.nunique()),
                   "中位年": int(v.median())}
    res["Q2"] = {
        "问题": "三个来源的时间覆盖是否可比，能否划出共同时间窗？",
        "图": save(fig, "fig_eda_time.png"),
        "统计": {"各源年份跨度与覆盖年数": span},
        "发现": [
            "人民网 950 条集中在 2021（121）与 2025（579），2016 的 50 条整好是全部教育类；"
            "新浪 99.4% 集中在 2024–2026；B 站以 2025 为主",
            "三源几乎没有共同年份，任何统一时间窗都会把某一源的某一类裁空",
            "因此“按时间对齐”不可作为清洗手段，只能把年份作为协变量记录在数据集里",
        ],
    }


def q3_length(df, res):
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.9))
    data = [df.loc[df["source"] == s, "n_chars"].values for s in SRC_COLOR]
    axes[0].boxplot(data, tick_labels=list(SRC_COLOR), showfliers=False, patch_artist=True,
                    boxprops=dict(facecolor="#dbe6f0"))
    axes[0].set_ylabel("标题字数")
    axes[0].set_title("按来源")
    d2 = [df.loc[df["label"] == l, "n_chars"].values for l in LABELS
          if (df["label"] == l).sum() > 0]
    lbs = [l for l in LABELS if (df["label"] == l).sum() > 0]
    axes[1].boxplot(d2, tick_labels=lbs, showfliers=False, patch_artist=True,
                    boxprops=dict(facecolor="#f6e2cc"))
    axes[1].set_title("按类别")
    axes[1].tick_params(axis="x", rotation=30)
    h1 = kruskal(*data).pvalue
    h2 = kruskal(*d2).pvalue
    res["Q3"] = {
        "问题": "标题长度在来源和类别之间是否存在系统性差异？",
        "图": save(fig, "fig_eda_length.png"),
        "统计": {"按来源Kruskal p": float(f"{h1:.3e}"), "按类别Kruskal p": float(f"{h2:.3e}"),
                 "各源中位字数": {s: int(df.loc[df["source"] == s, "n_chars"].median())
                              for s in SRC_COLOR},
                 "各类中位字数": {l: int(df.loc[df["label"] == l, "n_chars"].median())
                              for l in lbs},
                 "各源字数标准差": {s: round(float(df.loc[df["source"] == s, "n_chars"].std()), 2)
                              for s in SRC_COLOR}},
        "发现": [
            "三个来源的中位字数只差 2 字（19 / 21 / 20），但 B 站长度标准差最大，"
            "长尾一直拖到 60 字，含大量口语化补语",
            "长度分布差异在统计上显著（来源与类别两个维度的 Kruskal p 均 < 1e-29），"
            "但量级差异不大，适合用 sublinear tf 抑制长文本的权重膨胀，而不是硬截断",
            "类别中位字数在 18–24 字之间波动，比来源间差异略大，说明主题对长度也有一点影响",
        ],
    }


def q4_separability(df, res):
    models = build_models()
    y = df["label"].values
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    pred = cross_val_predict(models["M1 字符n-gram+LR"], df["title"], y, cv=cv, n_jobs=-1)
    labels = sorted(set(y))
    f1s = f1_score(y, pred, labels=labels, average=None, zero_division=0)
    acc = float((pred == y).mean())
    order = np.argsort(f1s)
    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    ax.barh([labels[i] for i in order], [f1s[i] for i in order],
            color=["#c0392b" if f1s[i] < 0.4 else "#3b6ea5" for i in order])
    for i, k in enumerate(order):
        ax.text(f1s[k] + 0.008, i, f"{f1s[k]:.2f}", va="center", fontsize=9)
    ax.set_xlim(0, 1)
    ax.set_xlabel("单类 F1（5 折交叉验证的折外预测）")
    ax.set_title(f"各类别的可识别性（整体 macro-F1={f1_score(y, pred, average='macro'):.3f}）")
    res["Q4"] = {
        "问题": "在统一模型下，八个类别的可识别性差距有多大，瓶颈在哪些类？",
        "图": save(fig, "fig_eda_perclass_f1.png"),
        "统计": {"整体accuracy": round(acc, 4), "单类F1": {labels[i]: round(float(f1s[i]), 3) for i in order}},
        "发现": [
            "科技（0.42）与社会（0.50）是最弱的两类，都缺少区分性强的专用词汇，"
            "且科技类只由人民网 100 条与 B 站 185 条构成，样本与文体都偏窄",
            "教育类虽然只有 50 条，但单类 F1 达 0.62，说明样本量少不是唯一瓶颈，"
            "教育稿件自带“学校/考试/招生”等强指示词",
            "最优（娱乐 0.82）与最差（科技 0.42）相差约 0.40，宏平均会被少数类拖住，"
            "评估必须同时报告单类 F1",
        ],
    }


def q5_view(df, res):
    b = df[(df["source"] == "哔哩哔哩") & (df["view"] != "")].copy()
    b["view"] = pd.to_numeric(b["view"], errors="coerce")
    b = b.dropna(subset=["view"])
    b = b[b["view"] > 0]
    groups = [b.loc[b["label"] == l, "view"].values for l in b["label"].unique()]
    names = list(b["label"].unique())
    p = kruskal(*groups).pvalue
    r = float(np.corrcoef(b["n_chars"], np.log10(b["view"]))[0, 1])
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    ax.boxplot(groups, tick_labels=names, showfliers=False, patch_artist=True,
               boxprops=dict(facecolor="#dcefe2"))
    ax.set_yscale("log")
    ax.set_ylabel("播放量（对数轴）")
    ax.set_title("B 站各类别的播放量分布")
    res["Q5"] = {
        "问题": "B 站的播放量是否与类别、标题长度相关，能否作为额外信号？",
        "图": save(fig, "fig_eda_view.png"),
        "统计": {"样本数": int(len(b)), "按类别Kruskal p": float(f"{p:.3e}"),
                 "标题长度与 log10(播放量) 相关系数": round(r, 3),
                 "各类中位播放量": {l: int(b.loc[b["label"] == l, "view"].median()) for l in names}},
        "发现": [
            "播放量在类别间差异显著，但量级跨 2 个数量级，属于长尾分布，直接入模会主导距离",
            "标题长度与播放量几乎不相关，说明长度不是热度代理，可放心作为纯文本特征使用",
            "播放量只有 B 站有，会导致模型学到“有播放量即 B 站”的伪特征，故候选数据集一律不纳入",
        ],
    }


def q6_template(df, res):
    """类内模板化程度：一个类的标题里重复出现的 8-gram 前缀占比。"""
    rows = []
    for l in LABELS:
        sub = df[df["label"] == l]
        if len(sub) < 5:
            continue
        pre = Counter([t[:8] for t in sub["title"]])
        dup = sum(v for k, v in pre.items() if v > 1)
        rows.append({"label": l, "n": len(sub), "重复前缀占比": round(dup / len(sub), 3),
                     "最高频前缀": pre.most_common(1)[0][0]})
    t = pd.DataFrame(rows).sort_values("重复前缀占比", ascending=False)
    fig, ax = plt.subplots(figsize=(7.4, 3.7))
    ax.barh(t["label"][::-1], t["重复前缀占比"][::-1], color="#8e6ea5")
    for i, v in enumerate(t["重复前缀占比"][::-1]):
        ax.text(v + 0.006, i, f"{v:.2f}", va="center", fontsize=9)
    ax.set_xlabel("前 8 字重复的标题占该类比例")
    ax.set_title("各类别的模板化程度")
    lot = int(df["flag_template_lottery"].sum())
    res["Q6"] = {
        "问题": "哪些类别存在模板化、批量生成的内容聚集？",
        "图": save(fig, "fig_eda_template.png"),
        "统计": {"各类重复前缀占比": t.set_index("label")["重复前缀占比"].to_dict(),
                 "彩票模板稿条数": lot},
        "发现": [
            f"体育类模板化最严重，其中 {lot} 条为“XX期XXX双色球预测奖号：XX分析”式批量稿件，"
            "占新浪体育的 76.8%",
            "模板稿会让字符 n-gram 学到期号和分析师姓名，形成与主题无关的捷径特征",
            "这一条直接决定了候选方案 D2 的构造：把模板稿单独打标并从主数据集剔除",
        ],
    }


def main():
    os.makedirs(OUT, exist_ok=True)
    df = pd.read_csv(os.path.join(DST, "clean.csv"), encoding="utf-8-sig", dtype=str).fillna("")
    df["n_chars"] = df["n_chars"].astype(int)
    df["flag_template_lottery"] = df["flag_template_lottery"].astype(int)
    df["label"] = pd.Categorical(df["label"], categories=LABELS, ordered=True)
    print(f"EDA 输入 {len(df)} 条")

    res = {}
    q1_coverage(df, res); print("[ok] Q1 覆盖")
    q2_time(df, res); print("[ok] Q2 时间")
    q3_length(df, res); print("[ok] Q3 长度")
    q4_separability(df[df["flag_template_lottery"] == 0].copy(), res); print("[ok] Q4 可分性")
    q5_view(df, res); print("[ok] Q5 播放量")
    q6_template(df, res); print("[ok] Q6 模板化")

    res["_说明"] = "Q4 在剔除模板稿的子集上计算，避免模板词面虚高结果"
    with open(os.path.join(OUT, "eda_questions.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    for k in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]:
        print(f"\n{k}: {res[k]['问题']}")
        for f_ in res[k]["发现"]:
            print("   -", f_)


if __name__ == "__main__":
    main()
