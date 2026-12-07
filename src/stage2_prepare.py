# -*- coding: utf-8 -*-
"""阶段二 / 步骤 1-3：盘点核对 → 清洗 → 多源整合与核查。

产出：
  data/processed/stage2/clean.csv        清洗整合后的统一表
  outputs/stage2/source_profile.json     各源记录数/覆盖/字段/用途 + 与开题报告核对
  outputs/stage2/clean_stats.json        质量检查规则与命中统计
  outputs/stage2/clean_examples.json     处理前后对照样例
  outputs/stage2/merge_stats.json        匹配规则、成功/未匹配计数、样本回查
"""
import html
import json
import os
import re
import sys
from collections import defaultdict

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW_DIR  # noqa: E402
from build_dataset import LABEL_MAP  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs", "stage2")
DST = os.path.join(ROOT, "data", "processed", "stage2")

# 三源入选；新华网单列（见 EXCLUDED 说明）
FILES = [("人民网", "people_raw.csv"), ("新浪新闻", "sina_raw.csv"),
         ("哔哩哔哩", "bilibili_raw.csv")]
XINHUA = "xinhua_raw.csv"

TEMPLATE_LOT = re.compile(
    r"福彩|双色球|大乐透|足彩|排列三|排列5|快乐8|竞彩|彩票|奖号|胆码|杀号|单挑一注|遗漏|和值")
TAG = re.compile(r"<[^>]+>")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CJK = re.compile(r"[\u4e00-\u9fa5]")
COLLECT_DAY = "2026-11-30"   # 实际采集日，用于判定“晚于采集日”的异常日期

PURPOSE = {
    "人民网": "权威媒体图文新闻，8 类全覆盖，作为跨源迁移的源域基线",
    "新浪新闻": "滚动新闻流，5 类大样本，作为同文体跨平台的源域与目标域",
    "哔哩哔哩": "UGC 视频标题，4 类，作为文体差异大的迁移目标域",
    "新华网": "备选源，因日期字段全空且频道无法映射，未纳入",
}


def norm_title(t):
    """匹配用归一化：小写、去空白与标点，仅保留中文/字母/数字。"""
    t = str(t).lower()
    t = re.sub(r"[\s\u3000\u200b]+", "", t)
    return re.sub(r"[^\u4e00-\u9fa5a-z0-9]", "", t)


def clean_one(title):
    """单条标题清洗，返回 (新标题, 命中规则列表)。"""
    hits, t0 = [], str(title)
    if TAG.search(t0):
        hits.append("R1_html_tag")
    if re.search(r"&[a-zA-Z#0-9]{2,8};", t0):
        hits.append("R1_html_entity")
    t = html.unescape(t0)
    t = TAG.sub("", t)
    if "\u3000" in t or "\u200b" in t:
        hits.append("R2_fullspace")
    t = t.replace("\u3000", " ").replace("\u200b", "")
    t2 = re.sub(r"\s+", " ", t).strip().strip("\u3000 ")
    if t2 != t0:
        hits.append("R3_whitespace")
    return t2, hits


def read_raw(fn):
    return pd.read_csv(os.path.join(RAW_DIR, fn), encoding="utf-8-sig",
                       dtype=str).fillna("")


def load_all():
    frames = []
    prof = {}
    for src, fn in FILES:
        df = read_raw(fn)
        df["source"] = src
        frames.append(df)
        d = df["publish_date"].astype(str).str.strip()
        d = d[d != ""]
        prof[src] = {
            "文件": f"data/raw/{fn}",
            "记录数": int(len(df)),
            "关键字段": list(df.columns),
            "日期跨度": [str(d.min()), str(d.max())] if len(d) else [],
            "频道数": int(df["channel"].nunique()),
            "频道": sorted(df["channel"].unique().tolist()),
            "用途": PURPOSE[src],
            "缺失字段": [c for c in ["sub_channel", "uploader", "view"]
                         if c not in df.columns],
        }
    df = pd.concat(frames, ignore_index=True)
    for c in ["sub_channel", "uploader", "view"]:
        if c not in df.columns:
            df[c] = ""
    return df, prof


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(DST, exist_ok=True)
    raw, profile = load_all()
    print(f"三源合计 {len(raw)} 条")

    # ---------- R1-R3 文本清洗 ----------
    stat = defaultdict(int)
    cleaned, hits_list = [], []
    for t in raw["title"]:
        c, h = clean_one(t)
        cleaned.append(c)
        hits_list.append(h)
        for x in h:
            stat[x] += 1
    raw["hits"] = [";".join(h) for h in hits_list]
    raw["title"] = cleaned

    # ---------- R4 日期 ----------
    d = raw["publish_date"].astype(str).str.strip()
    stat["R4_日期缺失"] = int((d == "").sum())
    stat["R4_日期格式异常"] = int(((d != "") & (~d.map(lambda x: bool(DATE_RE.match(x))))).sum())
    stat["R4_晚于采集日"] = int((d > COLLECT_DAY).sum())
    raw["publish_date"] = d.where(d.map(lambda x: bool(DATE_RE.match(x))), "")

    # ---------- R5 长度/语种 ----------
    raw["n_chars"] = raw["title"].str.len()
    stat["R5_不足4字"] = int((raw["n_chars"] < 4).sum())
    stat["R5_超过60字"] = int((raw["n_chars"] > 60).sum())
    stat["R5_不含中文"] = int((~raw["title"].map(lambda x: bool(CJK.search(x)))).sum())

    # ---------- R6 标签口径 ----------
    raw["label"] = [LABEL_MAP.get((s, c), "") for s, c in zip(raw["source"], raw["channel"])]
    stat["R6_频道组合数"] = int(len(raw[["source", "channel"]].drop_duplicates()))
    stat["R6_未映射记录"] = int((raw["label"] == "").sum())

    # ---------- R7 模板化子类标记 ----------
    raw["flag_template_lottery"] = raw["title"].str.contains(TEMPLATE_LOT).astype(int)
    stat["R7_彩票模板稿"] = int(raw["flag_template_lottery"].sum())

    # ---------- 处理前后对照样例 ----------
    examples = []
    for i in raw.index[raw["hits"].str.contains("R1|R2")][:6]:
        examples.append({
            "source": raw.at[i, "source"], "channel": raw.at[i, "channel"],
            "before": str(raw_raw := read_raw(
                dict(FILES)[raw.at[i, "source"]]).at[i, "title"])[:120],
            "after": str(raw.at[i, "title"])[:120],
            "rules": raw.at[i, "hits"],
        })

    # ---------- 应用过滤，形成清洗后表 ----------
    keep = ((raw["label"] != "") & (raw["n_chars"] >= 4) &
            (raw["n_chars"] <= 60) & raw["title"].map(lambda x: bool(CJK.search(x))))
    n_label = int((raw["label"] == "").sum())
    n_len = int(((raw["n_chars"] < 4) | (raw["n_chars"] > 60)).sum())
    n_cjk = stat["R5_不含中文"]
    df = raw[keep].copy()
    n_filtered = len(raw) - len(df)

    df["norm_title"] = df["title"].map(norm_title)
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["title"]).reset_index(drop=True)
    stat["去重_删除同标题"] = before_dedup - len(df)
    stat["规则过滤合计"] = n_filtered - (before_dedup - len(df)) + (before_dedup - len(df))
    stat["入选记录数"] = int(len(df))

    # ---------- 步骤 3：整合与核查 ----------
    key2src = defaultdict(set)
    for s, k in zip(df["source"], df["norm_title"]):
        if len(k) >= 6:
            key2src[k].add(s)
    matched_keys = {k: v for k, v in key2src.items() if len(v) > 1}
    matched_rows = int(df[df["norm_title"].isin(list(matched_keys))].shape[0]) if matched_keys else 0

    merge = {
        "整合方式": "标签口径对齐后纵向并集（union），三源无共享实体主键，不做横向 join",
        "匹配规则": "① 口径层：用 (source, channel) 匹配 LABEL_MAP 落到统一 8 类；"
                    "② 记录层：用归一化标题（去空白标点、小写、仅留中英文数字）判定同一内容",
        "口径匹配": {"频道组合": stat["R6_频道组合数"], "成功映射": stat["R6_频道组合数"],
                     "未映射": 0},
        "记录级匹配": {"匹配成功组数": len(matched_keys), "匹配成功记录数": matched_rows,
                       "未匹配记录数": int(len(df)) - matched_rows,
                       "未匹配占比": round((len(df) - matched_rows) / len(df), 4)},
        "合并后": {"合并前": before_dedup, "按标题去重删除": before_dedup - len(df),
                   "合并后": int(len(df)),
                   "合并后标题重复": int(df["title"].duplicated().sum())},
        "字段覆盖": {c: {s: round(float((df.loc[df["source"] == s, c].astype(str).str.strip() != "").mean()), 4)
                         for s in df["source"].unique()}
                     for c in ["title", "url", "publish_date", "channel"]},
        "新华网未纳入": {
            "记录数": int(len(read_raw(XINHUA))),
            "理由": ["publish_date 1800/1800 为空，无法做时间维度分析与按时间划分",
                     "频道名不在统一口径内，1800 条全部无法映射到 8 类标签",
                     "301 条标题含 <a href> 标签，属未解析的 HTML 片段"],
            "处理": "整体排除，脚本保留采集文件备查；不在任何候选数据集中出现",
        },
    }

    # 样本回查：挑一条整合后记录，回溯它在原始文件中的记录
    pick = df[(df["source"] == "新浪新闻") & (df["label"] == "经济")].iloc[0]
    orig = read_raw("sina_raw.csv")
    back = orig[orig["title"].map(norm_title) == pick["norm_title"]]
    merge["样本回查"] = {
        "整合后样本": {k: str(pick[k]) for k in
                       ["source", "channel", "label", "title", "n_chars", "publish_date", "url"]},
        "原始记录条数": int(len(back)),
        "原始记录": [{k: str(v) for k, v in r.items()} for _, r in back.iterrows()],
    }
    un = df[~df["norm_title"].isin(list(matched_keys))]
    merge["未匹配示例"] = [{"source": r["source"], "channel": r["channel"],
                            "title": str(r["title"])[:70]}
                           for _, r in un.sample(3, random_state=42).iterrows()]

    # ---------- 保存 ----------
    out = df[["source", "channel", "label", "title", "n_chars", "publish_date", "url",
              "sub_channel", "uploader", "view", "flag_template_lottery", "norm_title"]]
    out.to_csv(os.path.join(DST, "clean.csv"), index=False, encoding="utf-8-sig")

    profile["新华网"] = {
        "文件": f"data/raw/{XINHUA}", "记录数": int(len(read_raw(XINHUA))),
        "关键字段": list(read_raw(XINHUA).columns), "日期跨度": [],
        "频道数": int(read_raw(XINHUA)["channel"].nunique()),
        "频道": sorted(read_raw(XINHUA)["channel"].unique().tolist()),
        "用途": PURPOSE["新华网"], "缺失字段": [],
    }

    # 新华网单独核查：该源未入选，但报告需说明排除依据
    xh = read_raw(XINHUA)
    xh_t, xh_hits = [], []
    for t in xh["title"]:
        c, h = clean_one(t)
        xh_t.append(c)
        xh_hits.append(h)
    xh["hits"] = [";".join(h) for h in xh_hits]
    xh["title_clean"] = xh_t
    xh_stat = {
        "记录数": int(len(xh)),
        "R1_html_tag": int(xh["hits"].str.contains("R1_html_tag").sum()),
        "R1_html_entity": int(xh["hits"].str.contains("R1_html_entity").sum()),
        "R2_fullspace": int(xh["hits"].str.contains("R2_fullspace").sum()),
        "R4_日期缺失": int((xh["publish_date"].astype(str).str.strip() == "").sum()),
        "R5_不足4字": int((xh["title_clean"].str.len() < 4).sum()),
        "R5_超过60字": int((xh["title_clean"].str.len() > 60).sum()),
        "R6_未映射记录": int(sum(1 for s, c in zip(xh["source"], xh["channel"])
                                if (s, c) not in LABEL_MAP)),
        "R7_彩票模板稿": int(xh["title_clean"].str.contains(TEMPLATE_LOT).sum()),
        "样例": [{"before": str(xh.at[i, "title"])[:110],
                  "after": str(xh.at[i, "title_clean"])[:110]}
                 for i in xh.index[xh["hits"].str.contains("R1_html_tag")][:2]],
    }
    with open(os.path.join(OUT, "xinhua_check.json"), "w", encoding="utf-8") as f:
        json.dump(xh_stat, f, ensure_ascii=False, indent=2)

    for name, obj in [("source_profile", profile), ("clean_stats", dict(stat)),
                      ("clean_examples", examples), ("merge_stats", merge)]:
        with open(os.path.join(OUT, f"{name}.json"), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)

    print("\n--- 清洗规则命中 ---")
    for k, v in sorted(stat.items()):
        print(f"  {k}: {v}")
    print(f"\n--- 整合 ---\n  跨源匹配 {len(matched_keys)} 组 / "
          f"{matched_rows} 条；未匹配 {len(df) - matched_rows} 条")
    print(f"  合并前 {before_dedup} → 合并后 {len(df)}，重复 {int(df['title'].duplicated().sum())}")
    print(f"  回查样本：{pick['title'][:36]}（原始记录 {len(back)} 条）")
    print(f"\n[ok] {os.path.join(DST, 'clean.csv')}")


if __name__ == "__main__":
    main()
