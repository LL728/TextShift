# -*- coding: utf-8 -*-
"""阶段二 / 步骤 5-7：构建候选数据集 → 比较 → 选定 → 划分并保存。

产出：
  data/processed/stage2/ds1..ds6.csv     六套候选数据集
  outputs/stage2/candidate_cmp.json      比较表数据（含基线指标）
  outputs/stage2/split_record.csv        入选数据集的划分记录
  outputs/stage2/fig_candidate.png       候选方案对比图
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from baseline import build_models  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs", "stage2")
DST = os.path.join(ROOT, "data", "processed", "stage2")
CLEAN = os.path.join(DST, "clean.csv")

NEWS5 = ["时政", "国际", "经济", "体育", "娱乐"]
CROSS4 = ["体育", "娱乐", "科技", "社会"]


def build(df):
    """按设计规则生成六套候选数据集，返回 {id: (df, 说明字典)}"""
    no_tpl = df[df["flag_template_lottery"] == 0]
    cands = {}

    cands["D1"] = (df.copy(), {
        "名称": "全量并集（沿用阶段一）",
        "调整内容": "三源全部记录，仅做基础清洗与长度过滤",
        "设计依据": "保持与开题报告一致的参照系，作为其他方案的对照基线",
    })
    cands["D2"] = (no_tpl.copy(), {
        "名称": "剔除模板化子类",
        "调整内容": "在 D1 基础上删除 576 条彩票预测稿（占新浪体育 76.8%）",
        "设计依据": "EDA 发现该类为同模板批量稿件，词面上高度相似，构成捷径特征",
    })
    d3 = df[df["publish_date"] >= "2024-01-01"]
    cands["D3"] = (d3.copy(), {
        "名称": "统一时间窗 ≥2024",
        "调整内容": "只保留 2024-01-01 之后发布的记录",
        "设计依据": "检验 EDA 中“时间跨度严重不齐”能否通过裁剪消除",
    })
    d4 = no_tpl[(no_tpl["label"].isin(NEWS5)) & (no_tpl["source"].isin(["人民网", "新浪新闻"]))]
    cands["D4"] = (d4.copy(), {
        "名称": "固定 5 类·新闻双源",
        "调整内容": "限定 时政/国际/经济/体育/娱乐，仅取人民网与新浪新闻",
        "设计依据": "同文体跨平台，类别集合一致，跨源迁移指标可直接比较",
    })
    d5 = no_tpl[(no_tpl["label"].isin(CROSS4)) & (no_tpl["source"].isin(["人民网", "哔哩哔哩"]))]
    cands["D5"] = (d5.copy(), {
        "名称": "固定 4 类·跨文体",
        "调整内容": "限定 体育/娱乐/科技/社会，仅取人民网与 B 站",
        "设计依据": "官方图文 vs UGC 视频标题，文体差异最大的一组对照",
    })
    d6 = no_tpl[no_tpl["label"] != "教育"]
    cands["D6"] = (d6.copy(), {
        "名称": "去除单源小类",
        "调整内容": "在 D2 基础上删除教育类（仅人民网、全部来自 2016 年、50 条）",
        "设计依据": "EDA 发现该类单一来源且集中在同一年，任何跨源实验都无法评估",
    })
    return cands


def profile(df):
    vc = df["label"].value_counts()
    d = df["publish_date"].astype(str)
    d = d[d != ""]
    return {
        "样本数": int(len(df)),
        "类别数": int(df["label"].nunique()),
        "来源数": int(df["source"].nunique()),
        "来源": {k: int(v) for k, v in df["source"].value_counts().items()},
        "类别": {k: int(v) for k, v in vc.items()},
        "最大类/最小类": round(float(vc.max() / vc.min()), 2) if len(vc) else None,
        "不平衡比(次大类/最小类)": round(float(np.sort(vc.values)[-2] / vc.min()), 2) if len(vc) > 1 else None,
        "时间跨度": [str(d.min()), str(d.max())] if len(d) else [],
        "单源类别数": int((df.groupby("label")["source"].nunique() == 1).sum()),
    }


def quick_cv(df):
    """M0/M1/M2 五折 macro-F1，用于横向比较各候选方案。"""
    models = build_models()
    use = ["M0 多数类", "M1 字符n-gram+LR", "M2 字符n-gram+SVM"]
    y = df["label"].values
    n_splits = int(min(5, pd.Series(y).value_counts().min()))
    if n_splits < 2:
        return {}, n_splits
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    res = {}
    for m in use:
        o = cross_validate(models[m], df["title"], y, cv=cv,
                           scoring=["accuracy", "f1_macro"], n_jobs=-1)
        res[m] = {"accuracy": round(float(o["test_accuracy"].mean()), 4),
                  "macro_f1": round(float(o["test_f1_macro"].mean()), 4)}
        print(f"    {m}: acc={res[m]['accuracy']:.4f} macroF1={res[m]['macro_f1']:.4f}")
    return res, n_splits


def fig_cmp(cmp):
    ids = list(cmp.keys())
    m = "M1 字符n-gram+LR"
    vals = [cmp[i]["基线"].get(m, {}).get("macro_f1", np.nan) for i in ids]
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    bars = ax.bar(ids, vals, color=["#8fa8bf"] + ["#3b6ea5"] * (len(ids) - 1), width=0.6)
    for b, i in zip(bars, ids):
        v = cmp[i]["基线"].get(m, {}).get("macro_f1", np.nan)
        if not np.isnan(v):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.012, f"{v:.3f}",
                    ha="center", fontsize=9)
        ax.text(b.get_x() + b.get_width() / 2, 0.02,
                f"n={cmp[i]['样本数']}\n{cmp[i]['类别数']}类", ha="center",
                fontsize=8, color="white")
    ax.set_ylabel("macro-F1（5 折均值，M1）")
    ax.set_ylim(0, 1.0)
    ax.set_title("六套候选数据集的基线表现")
    ax.axhline(vals[0] if not np.isnan(vals[0]) else 0, ls="--", lw=0.8, color="#999")
    plt.tight_layout()
    p = os.path.join(OUT, "fig_candidate.png")
    plt.savefig(p, dpi=160)
    plt.close()
    return p


def main():
    os.makedirs(OUT, exist_ok=True)
    df = pd.read_csv(CLEAN, encoding="utf-8-sig", dtype=str).fillna("")
    df["n_chars"] = df["n_chars"].astype(int)
    df["flag_template_lottery"] = df["flag_template_lottery"].astype(int)
    print(f"清洗后表 {len(df)} 条")

    cands = build(df)
    cmp = {}
    for key, (sub, meta) in cands.items():
        print(f"\n[{key}] {meta['名称']} n={len(sub)}")
        p = profile(sub)
        base, k = quick_cv(sub)
        cmp[key] = {**meta, **p, "基线": base, "折数": k,
                    "折数不足说明": "最小类样本 < 5，折数随之下降" if k < 5 else ""}
        cols = ["source", "channel", "label", "title", "n_chars", "publish_date", "url",
                "flag_template_lottery"]
        sub[cols].to_csv(os.path.join(DST, f"{key.lower()}.csv"), index=False,
                         encoding="utf-8-sig")

    # ---------- 选定 + 划分 ----------
    chosen = "D2"
    base_df = cands[chosen][0].reset_index(drop=True)
    idx = np.arange(len(base_df))
    tr, tmp = train_test_split(idx, test_size=0.30, stratify=base_df["label"], random_state=42)
    va, te = train_test_split(tmp, test_size=0.50, stratify=base_df.loc[tmp, "label"],
                              random_state=42)
    split = pd.Series("", index=base_df.index)
    split.loc[tr], split.loc[va], split.loc[te] = "train", "dev", "test"
    base_df["split"] = split
    base_df[["source", "channel", "label", "title", "n_chars", "publish_date", "url", "split"]] \
        .to_csv(os.path.join(DST, "final_dataset.csv"), index=False, encoding="utf-8-sig")

    rec = base_df[["source", "label", "split"]].copy()
    rec.to_csv(os.path.join(OUT, "split_record.csv"), index=False, encoding="utf-8-sig")
    ct = pd.crosstab(base_df["label"], base_df["split"])
    ct = ct.reindex(columns=["train", "dev", "test"]).fillna(0).astype(int)

    payload = {
        "候选比较": cmp,
        "选定": {
            "数据集": chosen,
            "名称": cands[chosen][1]["名称"],
            "理由": [
                "8 类覆盖与来源覆盖均为满额，是三套可用方案中信息量最大的",
                "剔除 576 条模板稿后，体育类不再被单一模板词面主导，捷径特征减少",
                "样本量 4754，最小类（教育 50）仍满足 5 折分层，不会像 D3 那样丢掉类别",
            ],
            "保留子集": {
                "D4 固定 5 类·新闻双源": "回答“同文体跨平台迁移能保留多少性能”",
                "D5 固定 4 类·跨文体": "回答“官方图文与 UGC 标题之间的迁移损失有多大”",
            },
            "未选方案说明": {
                "D1": "含模板稿，作为对照保留，不作建模主集",
                "D3": "时间窗裁剪导致教育类消失、人民网科技类仅 7 条，类别覆盖崩塌",
                "D6": "仅比 D2 少一类，作为稳健性检查，不单独作为主集",
            },
        },
        "划分": {
            "方式": "按标签分层的 70/15/15 随机划分（random_state=42）",
            "train": int((base_df["split"] == "train").sum()),
            "dev": int((base_df["split"] == "dev").sum()),
            "test": int((base_df["split"] == "test").sum()),
            "交叉表": {lab: {s: int(ct.at[lab, s]) for s in ["train", "dev", "test"]}
                     for lab in ct.index},
            "注意": "跨源实验不按此划分，改为整源留出（训练源全部入 train，测试源全部入 test）",
        },
    }
    with open(os.path.join(OUT, "candidate_cmp.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    p = fig_cmp({k: {**v, "基线": v["基线"]} for k, v in cmp.items()})

    print("\n=== 候选方案对比 ===")
    for k, v in cmp.items():
        m1 = v["基线"].get("M1 字符n-gram+LR", {}).get("macro_f1", float("nan"))
        print(f"  {k} {v['名称']:<16} n={v['样本数']:<5} {v['类别数']}类 "
              f"{v['来源数']}源  M1={m1:.4f}  最大/最小={v['最大类/最小类']}")
    print(f"\n选定 {chosen}，划分 train/dev/test = "
          f"{payload['划分']['train']}/{payload['划分']['dev']}/{payload['划分']['test']}")
    print(f"[ok] {p}")


if __name__ == "__main__":
    main()
