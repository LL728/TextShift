# -*- coding: utf-8 -*-
"""阶段二 / 步骤 1-2：盘点原始数据 + 数据质量检查。

输出 outputs/stage2/audit.json，并在控制台打印摘要。
只读 data/raw 与 data/processed/dataset.csv，不修改任何原始文件。
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW_DIR, PROC_DIR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs", "stage2")
FILES = {
    "人民网": "people_raw.csv",
    "新浪新闻": "sina_raw.csv",
    "哔哩哔哩": "bilibili_raw.csv",
    "新华网": "xinhua_raw.csv",
}
TODAY = pd.Timestamp("2026-12-07")
DATE_OK = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ENTITY = re.compile(r"&[a-zA-Z#0-9]{2,8};")
TAG = re.compile(r"<[^>]+>")


def load(name, fn):
    p = os.path.join(RAW_DIR, fn)
    if not os.path.exists(p):
        return None
    return pd.read_csv(p, encoding="utf-8-sig", dtype=str).fillna("")


def fields_of(df):
    out = {}
    for c in df.columns:
        nonempty = int((df[c].astype(str).str.strip() != "").sum())
        out[c] = {"非空": nonempty, "缺失率": round(1 - nonempty / max(len(df), 1), 4)}
    return out


def date_check(s):
    """返回 (格式异常数, 未来日期数, 过早日期数, 最小, 最大)"""
    bad = future = early = 0
    ds = []
    for v in s:
        v = str(v).strip()
        if not v:
            continue
        if not DATE_OK.match(v):
            bad += 1
            continue
        ds.append(v)
    if ds:
        t = pd.to_datetime(pd.Series(ds), format="%Y-%m-%d", errors="coerce")
        future = int((t > TODAY).sum())
        early = int((t < pd.Timestamp("2010-01-01")).sum())
        return bad, future, early, min(ds), max(ds)
    return bad, 0, 0, "", ""


def audit_source(name, df):
    info = {"记录数": int(len(df)), "字段": list(df.columns)}
    info["字段完整性"] = fields_of(df)
    if "channel" in df.columns:
        info["频道分布"] = df["channel"].value_counts().to_dict()
    if "sub_channel" in df.columns:
        info["二级分区种类"] = int(df["sub_channel"].nunique())
    if "publish_date" in df.columns:
        bad, fut, early, lo, hi = date_check(df["publish_date"])
        info["日期"] = {"格式异常": bad, "晚于今天": fut, "早于2010": early,
                        "最早": lo, "最晚": hi}
    t = df["title"].astype(str)
    info["标题质量"] = {
        "空标题": int((t.str.strip() == "").sum()),
        "含HTML实体": int(t.map(lambda x: bool(ENTITY.search(x))).sum()),
        "含HTML标签": int(t.map(lambda x: bool(TAG.search(x))).sum()),
        "含全角空格": int(t.str.contains("\u3000").sum()),
        "含零宽字符": int(t.str.contains("\u200b").sum()),
        "首尾空白": int((t != t.str.strip()).sum()),
    }
    n = t.str.strip().str.len()
    info["标题长度"] = {"最短": int(n.min()), "最长": int(n.max()),
                        "均值": round(float(n.mean()), 2),
                        "不足4字": int((n < 4).sum()), "超过60字": int((n > 60).sum())}
    info["完全重复行"] = int(df.duplicated().sum())
    info["同源标题重复"] = int(df["title"].duplicated().sum())
    return info


def main():
    os.makedirs(OUT, exist_ok=True)
    raw, frames = {}, []
    print("=" * 68)
    print("步骤 1　盘点原始数据")
    print("=" * 68)
    for name, fn in FILES.items():
        df = load(name, fn)
        if df is None:
            print(f"[缺失] {name} {fn}")
            continue
        raw[name] = audit_source(name, df)
        print(f"\n【{name}】{len(df)} 条，{len(df.columns)} 字段：{', '.join(df.columns)}")
        d = raw[name].get("日期", {})
        if d:
            print(f"  日期跨度 {d['最早']} ~ {d['最晚']}；格式异常 {d['格式异常']}，"
                  f"晚于今天 {d['晚于今天']}，早于2010 {d['早于2010']}")
        q = raw[name]["标题质量"]
        bad = {k: v for k, v in q.items() if v}
        print(f"  标题问题：{bad if bad else '无'}")
        print(f"  长度 最短{raw[name]['标题长度']['最短']} 最长{raw[name]['标题长度']['最长']} "
              f"均值{raw[name]['标题长度']['均值']}；不足4字 {raw[name]['标题长度']['不足4字']}，"
              f"超60字 {raw[name]['标题长度']['超过60字']}")
        print(f"  完全重复行 {raw[name]['完全重复行']}，同源标题重复 {raw[name]['同源标题重复']}")
        if name != "新华网":
            frames.append(df.assign(_src=name))

    # 未被标签映射覆盖的 (source, channel)
    from build_dataset import LABEL_MAP
    print("\n" + "=" * 68)
    print("步骤 2　跨源合并前的口径核对")
    print("=" * 68)
    all_df = pd.concat(frames, ignore_index=True)
    print(f"三源合并（含新华网之外的三源）：{len(all_df)} 条")
    pairs = all_df[["_src", "channel"]].drop_duplicates()
    unmapped = [(s, c) for s, c in pairs.values.tolist()
                if (s if s != "_" else s, c) not in LABEL_MAP and (s, c) not in LABEL_MAP]
    print(f"频道组合 {len(pairs)} 个；未在 LABEL_MAP 中登记的：{unmapped if unmapped else '无'}")

    # 跨源标题重复（用于步骤 3 的匹配统计）
    t2s = defaultdict(set)
    for s, t in zip(all_df["_src"], all_df["title"].astype(str).str.strip()):
        t2s[t].add(s)
    cross = {t: v for t, v in t2s.items() if len(v) > 1}
    print(f"不同来源出现同一标题的组数：{len(cross)}")
    dup_rows = int(sum(1 for t in all_df["title"].astype(str).str.strip() if t in cross))
    print(f"这些标题涉及的记录数：{dup_rows}（去重后保留 {len(cross)} 条）")

    # 已入库数据核对
    ds = pd.read_csv(os.path.join(PROC_DIR, "dataset.csv"), encoding="utf-8-sig", dtype=str).fillna("")
    print(f"\n已入库 dataset.csv：{len(ds)} 条，{ds['label'].nunique()} 类")
    print("  来源 × 类别：")
    print(pd.crosstab(ds["source"], ds["label"]).to_string())

    payload = {"raw": raw,
               "三源合计": int(len(all_df)),
               "跨源同标题组数": len(cross),
               "跨源同标题涉及记录": dup_rows,
               "dataset": {"记录数": int(len(ds)),
                           "类别数": int(ds["label"].nunique()),
                           "交叉表": pd.crosstab(ds["source"], ds["label"]).to_dict()}}
    with open(os.path.join(OUT, "audit.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"\n[ok] {os.path.join(OUT, 'audit.json')}")


if __name__ == "__main__":
    main()
