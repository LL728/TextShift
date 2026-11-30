# -*- coding: utf-8 -*-
"""基线实验：同源 5 折交叉验证 + 跨源迁移测试，输出指标与图表。

模型：
  M0 多数类（参照下限）
  M1 字符 n-gram TF-IDF + 逻辑回归
  M2 字符 n-gram TF-IDF + 线性 SVM
  M3 分词词级 TF-IDF + 朴素贝叶斯
  M4 分词词级 TF-IDF + 线性 SVM
"""
import json
import os
import sys

import jieba
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PROC_DIR, OUT_DIR  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
jieba.setLogLevel(20)


def tok(s):
    return [w for w in jieba.lcut(s) if w.strip()]


def build_models():
    """返回 {模型名: 无参可克隆的 Pipeline}"""
    char = lambda n: TfidfVectorizer(analyzer="char_wb", ngram_range=(1, n),
                                     min_df=2, max_features=30000, sublinear_tf=True)
    word = TfidfVectorizer(analyzer="word", tokenizer=tok, token_pattern=None,
                           min_df=2, max_features=30000, sublinear_tf=True)
    return {
        "M0 多数类": Pipeline([("v", char(2)),
                              ("c", DummyClassifier(strategy="most_frequent"))]),
        "M1 字符n-gram+LR": Pipeline([("v", char(3)),
                                     ("c", LogisticRegression(max_iter=3000, C=2.0,
                                                              class_weight="balanced"))]),
        "M2 字符n-gram+SVM": Pipeline([("v", char(4)),
                                      ("c", LinearSVC(class_weight="balanced", C=1.0))]),
        "M3 分词+NB": Pipeline([("v", word),
                               ("c", ComplementNB(alpha=0.6))]),
        "M4 分词+SVM": Pipeline([("v", word),
                                ("c", LinearSVC(class_weight="balanced", C=1.0))]),
    }


def score(y_true, y_pred):
    return {
        "accuracy": round(accuracy_score(y_true, y_pred), 4),
        "macro_f1": round(f1_score(y_true, y_pred, average="macro", zero_division=0), 4),
        "weighted_f1": round(f1_score(y_true, y_pred, average="weighted", zero_division=0), 4),
    }


def same_source_cv(df, models):
    """每个来源内部做 5 折分层交叉验证。"""
    res = {}
    for src in ["人民网", "新浪新闻", "哔哩哔哩"]:
        sub = df[df["source"] == src]
        y = sub["label"].values
        min_cnt = pd.Series(y).value_counts().min()
        n_splits = int(min(5, min_cnt))
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        for name, pipe in models.items():
            out = cross_validate(pipe, sub["title"], y, cv=cv,
                                 scoring=["accuracy", "f1_macro"], n_jobs=-1)
            res[f"{src}|{name}"] = {
                "accuracy": round(out["test_accuracy"].mean(), 4),
                "macro_f1": round(out["test_f1_macro"].mean(), 4),
                "n_splits": n_splits,
                "n": int(len(sub)),
            }
            print(f"[CV] {src} {name}: macroF1={res[f'{src}|{name}']['macro_f1']}")
    return res


def fixed_label_cv(df, models):
    """固定标签集合做同源交叉验证，避免各源类别数不同导致 macro-F1 不可比。"""
    sets = {
        "5类(政/国际/经/体/娱)": ["时政", "国际", "经济", "体育", "娱乐"],
        "4类(体/娱/科/社)": ["体育", "娱乐", "科技", "社会"],
    }
    res = {}
    for set_name, labels in sets.items():
        for src in ["人民网", "新浪新闻", "哔哩哔哩"]:
            sub = df[(df["source"] == src) & (df["label"].isin(labels))]
            if sub["label"].nunique() < len(labels) or len(sub) < 60:
                continue   # 该来源在此标签集合下类别不全，跳过
            cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
            for name, pipe in models.items():
                out = cross_validate(pipe, sub["title"], sub["label"].values, cv=cv,
                                     scoring=["accuracy", "f1_macro"], n_jobs=-1)
                res[f"{set_name}|{src}|{name}"] = {
                    "accuracy": round(out["test_accuracy"].mean(), 4),
                    "macro_f1": round(out["test_f1_macro"].mean(), 4),
                    "n": int(len(sub)), "classes": len(labels),
                }
    return res


def fig_fixed_cv(fx):
    panels = [("5类(政/国际/经/体/娱)", ["人民网", "新浪新闻"]),
              ("4类(体/娱/科/社)", ["人民网", "哔哩哔哩"])]
    models = ["M1 字符n-gram+LR", "M2 字符n-gram+SVM", "M4 分词+SVM"]
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.9))
    for ax, (sn, srcs) in zip(axes, panels):
        x = np.arange(len(models))
        w = 0.8 / len(srcs)
        for i, s in enumerate(srcs):
            vals = [fx.get(f"{sn}|{s}|{m}", {}).get("macro_f1", np.nan) for m in models]
            ax.bar(x + (i - (len(srcs) - 1) / 2) * w, vals, w, label=s,
                   color=["#3b6ea5", "#d98324", "#4c9f70"][i])
            for j, v in enumerate(vals):
                if not np.isnan(v):
                    ax.text(j + (i - (len(srcs) - 1) / 2) * w, v + 0.01,
                            f"{v:.2f}", ha="center", fontsize=8)
        ax.set_xticks(x, ["M1 字符+LR", "M2 字符+SVM", "M4 分词+SVM"], fontsize=9)
        ax.set_ylim(0, 1.0)
        ax.set_title(sn, fontsize=10)
        ax.legend(frameon=False, fontsize=9)
    axes[0].set_ylabel("macro-F1（5 折均值）")
    plt.tight_layout()
    p = os.path.join(OUT_DIR, "fig_fixed_cv.png")
    plt.savefig(p, dpi=160)
    plt.close()
    return p


def cross_source(df, models):
    """训练源 → 测试源，仅保留两侧共有的标签。"""
    pairs = [("人民网", "新浪新闻"), ("新浪新闻", "人民网"),
             ("人民网+新浪新闻", "哔哩哔哩"), ("人民网", "哔哩哔哩"),
             ("新浪新闻", "哔哩哔哩")]
    res, detail = {}, {}
    for tr_s, te_s in pairs:
        tr = df[df["source"].isin(tr_s.split("+"))]
        te = df[df["source"] == te_s]
        common = sorted(set(tr["label"]) & set(te["label"]))
        tr, te = tr[tr["label"].isin(common)], te[te["label"].isin(common)]
        for name, pipe in models.items():
            pipe.fit(tr["title"], tr["label"])
            pred = pipe.predict(te["title"])
            s = score(te["label"].values, pred)
            s.update({"train_n": int(len(tr)), "test_n": int(len(te)),
                      "classes": common})
            res[f"{tr_s}->{te_s}|{name}"] = s
            print(f"[XS] {tr_s}->{te_s} {name}: acc={s['accuracy']} mF1={s['macro_f1']}")
        detail[f"{tr_s}->{te_s}"] = {
            "classes": common, "train_n": int(len(tr)), "test_n": int(len(te)),
            "label_dist_test": te["label"].value_counts().to_dict(),
        }
    return res, detail


def fig_model_cmp(cv_res):
    models = ["M0 多数类", "M1 字符n-gram+LR", "M2 字符n-gram+SVM",
              "M3 分词+NB", "M4 分词+SVM"]
    srcs = ["人民网", "新浪新闻", "哔哩哔哩"]
    mat = np.array([[cv_res[f"{s}|{m}"]["macro_f1"] for s in srcs] for m in models])
    x = np.arange(len(models))
    w = 0.26
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    for i, s in enumerate(srcs):
        ax.bar(x + (i - 1) * w, mat[:, i], w, label=s,
               color=["#3b6ea5", "#d98324", "#4c9f70"][i])
        for j, v in enumerate(mat[:, i]):
            ax.text(j + (i - 1) * w, v + 0.008, f"{v:.2f}", ha="center", fontsize=7.5)
    ax.set_xticks(x)
    ax.set_xticklabels(models, fontsize=9)
    ax.set_ylabel("macro-F1（5 折均值）")
    ax.set_ylim(0, 1.02)
    ax.set_title("同源分类：不同特征与模型的表现")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    plt.tight_layout()
    p = os.path.join(OUT_DIR, "fig_model_cmp.png")
    plt.savefig(p, dpi=160)
    plt.close()
    return p


def fig_transfer(xs_res):
    """训练源 × 测试源 的 macro-F1 热力图（M1）。"""
    trs = ["人民网", "新浪新闻", "人民网+新浪新闻"]
    tes = ["人民网", "新浪新闻", "哔哩哔哩"]
    mat = np.full((len(trs), len(tes)), np.nan)
    for i, tr in enumerate(trs):
        for j, te in enumerate(tes):
            k = f"{tr}->{te}|M1 字符n-gram+LR"
            if k in xs_res and not (tr == "新浪新闻" and te == "哔哩哔哩"):
                mat[i, j] = xs_res[k]["macro_f1"]
    # 新浪→B 站只有 2 类共有标签，与其他格（4/5 类）不可比，故留空并标注
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    im = ax.imshow(np.ma.masked_invalid(mat), cmap="YlGnBu", vmin=0.3, vmax=0.95)
    ax.set_xticks(range(len(tes)), tes)
    ax.set_yticks(range(len(trs)), trs)
    for i in range(len(trs)):
        for j in range(len(tes)):
            if trs[i] == "新浪新闻" and tes[j] == "哔哩哔哩":
                ax.text(j, i, "2 类\n不可比", ha="center", va="center",
                        color="#888", fontsize=9)
            elif not np.isnan(mat[i, j]):
                ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center",
                        color="black", fontsize=11)
            else:
                ax.text(j, i, "同源", ha="center", va="center", color="#999", fontsize=9)
    ax.set_xlabel("测试来源")
    ax.set_ylabel("训练来源")
    ax.set_title("跨源迁移的 macro-F1（M1 模型）")
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    plt.tight_layout()
    p = os.path.join(OUT_DIR, "fig_transfer.png")
    plt.savefig(p, dpi=160)
    plt.close()
    return p


def main():
    df = pd.read_csv(os.path.join(PROC_DIR, "dataset.csv"), encoding="utf-8-sig")
    models = build_models()
    cv_res = same_source_cv(df, models)
    fx_res = fixed_label_cv(df, models)
    xs_res, xs_detail = cross_source(df, models)
    p1 = fig_model_cmp(cv_res)
    p3 = fig_fixed_cv(fx_res)
    p2 = fig_transfer(xs_res)
    print("[ok]", p1, p2, p3)

    payload = {"cv": cv_res, "cv_fixed": fx_res,
               "cross_source": xs_res, "cross_detail": xs_detail}
    with open(os.path.join(OUT_DIR, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print("[ok] metrics.json")


if __name__ == "__main__":
    main()
