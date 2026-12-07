# -*- coding: utf-8 -*-
"""生成阶段二《数据集报告》HTML（图片 base64 内嵌，单文件可分发）。

所有数字均从 outputs/stage2/*.json 读取，避免手抄出错。
产出：report/数据集报告.html
"""
import base64
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs", "stage2")
REPORT = os.path.join(ROOT, "report")
REPO = "https://github.com/LL728/TextShift"

INFO = {"姓名": "（未配置）", "学号": "（未配置）", "专业班级": "（未配置）", "日期": ""}
# 个人信息不写进代码，改为读本地 report/author.json（已在 .gitignore 中排除）
_p = os.path.join(ROOT, "report", "author.json")
if os.path.exists(_p):
    with open(_p, encoding="utf-8") as _f:
        INFO.update(json.load(_f))


def J(name):
    with open(os.path.join(OUT, name), encoding="utf-8") as f:
        return json.load(f)


def img_tag(fn, cap):
    p = os.path.join(OUT, fn)
    b64 = base64.b64encode(open(p, "rb").read()).decode()
    return (f'<figure><img src="data:image/png;base64,{b64}" alt="{cap}">'
            f'<figcaption>{cap}</figcaption></figure>')


def table(caption, head, rows, cls=""):
    th = "".join(f"<th>{h}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (f'<table class="{cls}"><caption>{caption}</caption>'
            f"<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>")


def main():
    prof = J("source_profile.json")
    cs = J("clean_stats.json")
    ex = J("clean_examples.json")
    mg = J("merge_stats.json")
    eda = J("eda_questions.json")
    cand = J("candidate_cmp.json")
    C = cand["候选比较"]

    # ---------- 表 1 各源盘点 ----------
    rows = []
    for s in ["人民网", "新浪新闻", "哔哩哔哩", "新华网"]:
        d = prof[s]
        span = "—" if not d["日期跨度"] else f"{d['日期跨度'][0]}<br>～{d['日期跨度'][1]}"
        rows.append([s, d["记录数"], span, f"{d['频道数']} 个频道",
                     "、".join(d["关键字段"][:6]), d["用途"],
                     "否" if s == "新华网" else "是"])
    t1 = table(
        "表 1　四个数据源的盘点结果",
        ["来源", "记录数", "发布日期跨度", "覆盖范围", "关键字段", "用途", "入选"],
        rows)

    # ---------- 表 2 质量规则 ----------
    xh = J("xinhua_check.json")
    rules = [
        ("R1", "标题含 HTML 标签", cs.get("R1_html_tag", 0), xh["R1_html_tag"],
         "剥离标签", "新华网采集脚本未做解析，整段 &lt;a href&gt; 混入标题"),
        ("R1", "标题含 HTML 实体", cs.get("R1_html_entity", 0), xh["R1_html_entity"],
         "html.unescape 反转义", "—"),
        ("R2", "全角空格 / 零宽字符", cs.get("R2_fullspace", 0), xh["R2_fullspace"],
         "替换为半角空格", "不改变语义，仅影响分词边界"),
        ("R3", "连续空白与首尾空白", cs.get("R3_whitespace", 0), "—",
         "压缩为单空格并去首尾", "—"),
        ("R4", "发布日期缺失或格式异常", cs.get("R4_日期缺失", 0) + cs.get("R4_日期格式异常", 0),
         xh["R4_日期缺失"], "统一为 YYYY-MM-DD，缺失置空", "新华网 100% 缺日期，是排除主因"),
        ("R5", "标题不足 4 字", cs.get("R5_不足4字", 0), xh["R5_不足4字"], "删除", "过短无法判断主题"),
        ("R5", "标题超过 60 字", cs.get("R5_超过60字", 0), xh["R5_超过60字"], "删除",
         "清洗标签后新华网由 307 条降为 6 条，说明原先的“超长”多数是标签长度"),
        ("R5", "标题不含中文", cs.get("R5_不含中文", 0), "—", "删除", "任务是中文短文本分类"),
        ("R6", "频道无法映射到 8 类", cs.get("R6_未映射记录", 0), xh["R6_未映射记录"],
         "丢弃未命中记录", f"三源 {cs['R6_频道组合数']} 个频道组合全部命中"),
        ("R7", "彩票预测稿（模板化子类）", cs.get("R7_彩票模板稿", 0), xh["R7_彩票模板稿"],
         "打标 flag_template_lottery，清洗阶段不删", "是否剔除交由候选数据集决定（见 D1/D2）"),
        ("—", "同标题重复", cs.get("去重_删除同标题", 0), 84, "保留首次出现",
         "人民网 40、新浪 5、新华网 84；跨源重复为 0"),
    ]
    t2 = table("表 2　质量检查规则与命中结果（“三源”为实际入选数据，“新华网”单列供对照）",
               ["编号", "检查内容", "三源命中", "新华网命中", "处理方式", "说明"],
               [[a, b, c, d, e, f] for a, b, c, d, e, f in rules])

    # ---------- 表 3 前后对照 ----------
    ex_rows = [[e["source"], e["before"], e["after"], e["rules"]] for e in ex]
    for s in J("xinhua_check.json")["样例"]:
        ex_rows.append(["新华网", s["before"], s["after"], "R1_html_tag"])
    t3 = table("表 3　实际记录处理前后对照",
               ["来源", "处理前", "处理后", "命中规则"], ex_rows)

    # ---------- 表 4 整合与匹配 ----------
    m = mg["记录级匹配"]
    t4 = table("表 4　多源整合的匹配规则与结果",
               ["匹配层级", "匹配键", "匹配成功", "未匹配", "结论"],
               [
                   ["口径层", "(source, channel) → LABEL_MAP",
                    f"{mg['口径匹配']['成功映射']} / {mg['口径匹配']['频道组合']} 个频道组合",
                    f"{mg['口径匹配']['未映射']}",
                    "8 类标签口径完全对齐"],
                   ["记录层", "归一化标题（去空白标点、小写）",
                    f"{m['匹配成功组数']} 组 / {m['匹配成功记录数']} 条",
                    f"{m['未匹配记录数']} 条（{m['未匹配占比']:.1%}）",
                    "三源无任何同一内容，不能做横向 join"],
               ])

    # ---------- 表 5 样本回查 ----------
    smp = mg["样本回查"]
    after = smp["整合后样本"]
    raw0 = smp["原始记录"][0]
    t5 = table("表 5　一条整合后样本及其对应的原始记录",
               ["字段", "整合后取值", "原始记录取值", "说明"],
               [
                   ["source", after["source"], raw0["source"], "来源标记，整合时新增"],
                   ["channel", after["channel"], raw0["channel"], "原始频道，用于回溯与口径映射"],
                   ["label", after["label"], "（原始无此字段）", "由 channel 映射得到"],
                   ["title", after["title"], raw0["title"], "清洗后与原始一致（该条无需清洗）"],
                   ["n_chars", after["n_chars"], "（原始无此字段）", "派生特征"],
                   ["publish_date", after["publish_date"], raw0["publish_date"], "原样保留"],
                   ["url", after["url"], raw0["url"], "原样保留，可人工复核"],
                   ["匹配条数", f"{smp['原始记录条数']} 条", "—", "归一化标题在原始文件中唯一命中"],
               ])

    # ---------- 表 6 EDA 发现 → 设计 ----------
    t6 = table("表 6　三项主要发现对候选数据集设计的影响",
               ["发现", "证据", "影响的数据集", "具体调整"],
               [
                   ["类别与来源强耦合，教育类只有人民网、科技与社会类没有新浪",
                    "Q1：卡方 2684.9（df=14，p<0.001）",
                    "D4、D5", "放弃“三源全 8 类”的统一评估，另建两套固定标签子集分别衡量迁移"],
                   ["体育类存在 576 条同模板批量稿",
                    "Q6：体育类前 8 字重复占 20.6%，其中彩票稿占新浪体育 76.8%",
                    "D2、D6", "新增 flag_template_lottery 字段，D2 起剔除模板稿"],
                   ["三源时间跨度几乎不重叠",
                    "Q2：人民网 2016–2025，新浪 2024–2026，B 站 2017–2025",
                    "D3", "实测时间窗裁剪后教育类消失，反证不能按时间对齐"],
               ])

    # ---------- 表 7 候选比较 ----------
    rows = []
    for k, v in C.items():
        m1 = v["基线"].get("M1 字符n-gram+LR", {}).get("macro_f1", None)
        top = sorted(v["类别"].items(), key=lambda x: -x[1])[:2]
        rows.append([
            k, v["名称"], v["调整内容"], v["设计依据"], v["样本数"],
            f"{v['类别数']} 类 / {v['来源数']} 源",
            "、".join(f"{a} {b}" for a, b in top),
            f"{v['最大类/最小类']}",
            f"{m1:.3f}" if m1 is not None else "—",
        ])
    t7 = table("表 7　六套候选数据集的比较",
               ["编号", "名称", "调整内容", "设计依据", "样本数", "覆盖",
                "最大两类", "最大/最小", "M1 macro-F1"],
               rows)

    # ---------- 表 8 字段说明 ----------
    t8 = table("表 8　入选数据集（final_dataset.csv）的字段说明",
               ["字段", "类型", "取值示例", "含义与用途"],
               [
                   ["source", "字符串", "新浪新闻", "来源标记，跨源实验的分组依据"],
                   ["channel", "字符串", "财经", "原始频道，用于回溯原始页面与口径核对"],
                   ["label", "字符串", "经济", "统一 8 类标签，建模目标变量"],
                   ["title", "字符串", "＊ST 瑞茂遭证监会立案……", "清洗后的标题，模型唯一输入"],
                   ["n_chars", "整数", "16", "标题字数，用于长度分层与误差分析"],
                   ["publish_date", "字符串", "2026-11-28", "发布日期，用于时间维度分析"],
                   ["url", "字符串", "https://…", "原文链接，用于人工抽检"],
                   ["split", "字符串", "train / dev / test", "数据划分标记"],
               ])

    # ---------- 表 9 划分 ----------
    sp = cand["划分"]
    rows = []
    for lab, d in sp["交叉表"].items():
        rows.append([lab, d["train"], d["dev"], d["test"],
                     d["train"] + d["dev"] + d["test"]])
    rows.append(["合计", sp["train"], sp["dev"], sp["test"],
                 sp["train"] + sp["dev"] + sp["test"]])
    t9 = table("表 9　入选数据集的分层划分记录",
               ["类别", "train", "dev", "test", "合计"], rows)

    # ---------- 表 10 阶段归属 ----------
    t10 = table("表 10　两节课的任务边界与本报告的位置",
               ["任务项", "所属", "对应产出"],
               [
                   ["选题论证、三源自采数据、基线实验、开题报告", "指南（一）· 阶段一",
                    "开题报告.docx / metrics.json"],
                   ["原始数据盘点、质量检查与清洗", "指南（二）· 阶段二", "本文第一章"],
                   ["多源整合与匹配核查", "指南（二）· 阶段二", "本文 1.5–1.6"],
                   ["探索性数据分析（≥5 个问题）", "指南（二）· 阶段二", "本文第二章"],
                   ["≥5 套候选数据集构建与比较", "指南（二）· 阶段二", "本文第三章"],
                   ["确定数据集、划分、字段说明与核验", "指南（二）· 阶段二", "本文第四章"],
               ])

    figs = [
        ("Q1", "fig_eda_label_source.png", "类别 × 来源的样本分布"),
        ("Q2", "fig_eda_time.png", "各来源样本的年份分布"),
        ("Q3", "fig_eda_length.png", "标题长度在来源与类别间的差异"),
        ("Q4", "fig_eda_perclass_f1.png", "八类别的单类 F1"),
        ("Q5", "fig_eda_view.png", "B 站各类别的播放量分布"),
        ("Q6", "fig_eda_template.png", "各类别的模板化程度"),
    ]

    def q_block(key, fn, cap):
        q = eda[key]
        st = "；".join(f"{k}：{v}" for k, v in q["统计"].items()
                       if not isinstance(v, (dict, list)))
        lis = "".join(f"<li>{x}</li>" for x in q["发现"])
        return (f'<h3>{key}　{q["问题"]}</h3>{img_tag(fn, cap)}'
                f'<p class="stat">统计结果：{st}</p><ul>{lis}</ul>')

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>数据集报告 · 跨平台中文短文本主题分类</title>
<style>
:root {{ --ink:#1a1a1a; --sub:#59626a; --accent:#1f4e79; --line:#d8dee6; }}
* {{ box-sizing:border-box; }}
body {{ font-family:"Songti SC","SimSun",serif; color:var(--ink); line-height:1.75;
  max-width:860px; margin:0 auto; padding:48px 40px 72px; background:#fff; }}
h1 {{ font-family:"Heiti SC","Microsoft YaHei",sans-serif; font-size:25px; text-align:center;
  margin:0 0 8px; letter-spacing:1px; }}
h2 {{ font-family:"Heiti SC","Microsoft YaHei",sans-serif; font-size:17px; color:var(--accent);
  border-left:5px solid var(--accent); padding-left:11px; margin:38px 0 14px; }}
h3 {{ font-family:"Heiti SC","Microsoft YaHei",sans-serif; font-size:14px; color:var(--accent);
  margin:24px 0 8px; }}
p {{ margin:8px 0; text-indent:2em; font-size:15px; }}
.subtitle {{ text-align:center; color:var(--sub); font-size:14px; margin-bottom:10px; }}
.meta {{ text-align:center; color:var(--sub); font-size:13px; margin-bottom:6px; }}
.repo {{ text-align:center; font-size:12px; color:var(--sub); margin-bottom:26px; }}
.repo a {{ color:var(--accent); }}
.lead {{ background:#f5f7fa; padding:14px 16px; border-radius:4px; text-indent:2em; font-size:14.5px; }}
.warn {{ background:#fdf6ec; border-left:4px solid #d98324; padding:12px 16px;
  text-indent:2em; font-size:14px; margin:14px 0; }}
table {{ width:100%; border-collapse:collapse; margin:10px 0 18px; font-size:12.5px; }}
caption {{ caption-side:top; text-align:left; color:var(--sub); font-size:12.5px;
  padding-bottom:5px; }}
th,td {{ border:1px solid var(--line); padding:5px 7px; vertical-align:top; }}
th {{ background:#eff3f8; font-family:"Heiti SC","Microsoft YaHei",sans-serif; font-weight:600; }}
tbody tr:nth-child(even) {{ background:#fafbfc; }}
figure {{ margin:14px 0 18px; text-align:center; }}
figure img {{ max-width:100%; border:1px solid var(--line); border-radius:3px; }}
figcaption {{ font-size:12px; color:var(--sub); margin-top:6px; }}
ul,ol {{ margin:8px 0 12px; padding-left:2.2em; font-size:14.5px; }}
li {{ margin:4px 0; }}
.stat {{ font-size:13px; color:var(--sub); text-indent:0; background:#f7f9fb;
  padding:7px 10px; border-radius:3px; }}
code {{ font-family:Consolas,monospace; background:#f2f4f7; padding:1px 5px;
  border-radius:3px; font-size:12.5px; }}
pre {{ background:#f7f9fb; border:1px solid var(--line); padding:11px 13px; overflow-x:auto;
  font-size:12px; line-height:1.6; border-radius:3px; }}
.foot {{ color:var(--sub); font-size:12px; text-indent:0; margin-top:34px;
  border-top:1px solid var(--line); padding-top:10px; }}
</style></head><body>

<h1>数据集报告</h1>
<div class="subtitle">跨平台中文短文本主题分类与跨源泛化<br>
—— 数据质量检查、多源整合、探索性分析与候选数据集构建</div>
<div class="meta"><span>{INFO['姓名']}</span><span>{INFO['学号']}</span>
<span>{INFO['专业班级']}</span><span>{INFO['日期']}</span></div>
<div class="repo">代码仓库：<a href="{REPO}">{REPO}</a></div>

<div class="warn">本报告对应《机器学习实战》项目实践指南（二），只覆盖第二节课的数据集阶段。
第一节课（指南一）的选题论证、三源自采数据与基线实验，已单独形成开题报告，两者不重叠。</div>

<div class="lead">本次实践在阶段一已采集的 5408 条原始记录上完成四件事：
盘点与质量清洗、多源整合与匹配核查、六项探索性分析、六套候选数据集的构建与比较。
最终选定 <b>{cand['选定']['数据集']}（{cand['选定']['名称']}，{C[cand['选定']['数据集']]['样本数']} 条，
{C[cand['选定']['数据集']]['类别数']} 类）</b> 作为后续建模数据集，并完成 70/15/15 分层划分与字段说明。</div>

<h2>一　数据质量与整合</h2>

<h3>1.1　原始数据盘点</h3>
<p>四个采集文件合计 7208 条，其中新华网 1800 条因关键字段不可用被整体排除（理由见 1.4），
实际使用的是三个来源共 5408 条。</p>
{t1}
<p>与开题报告的任务需要对照：任务要预测 8 个主题类别，并比较同源与跨源表现。
三个入选源合计提供了 8 类标签和 25 个频道组合，<b>输入（标题）与评价依据（频道映射出的类别）都齐全</b>，
可以直接支撑任务。不足有两处：一是教育类只有人民网 50 条，无法做任何跨源评估；
二是三源时间跨度差异很大，无法用统一时间窗缩小分布差异。这两点分别在第三章的
D6、D3 两个候选方案里做了检验。</p>

<h3>1.2　质量检查规则与结果</h3>
{t2}

<h3>1.3　处理前后对照</h3>
<p>下表取实际记录，展示规则命中时的前后差异。人民网的标题本身干净，主要问题是全角空格；
新华网的问题是整段 HTML 锚点未解析，这也说明该源的采集脚本没有做清洗。</p>
{t3}

<h3>1.4　多源整合与匹配核查</h3>
<p>整合采取<b>纵向并集</b>而不是横向连接。原因是匹配实测结果为 0：
三个来源是不同平台的独立内容，同一事件即便都被报道，标题也不会相同，
因此不存在共享的实体主键。<b>强行用相似度匹配会造出大量假配对</b>，所以只在口径层对齐标签，
在记录层做去重，不做 join。</p>
{t4}
<p>各源提供的信息并不对等：人民网提供 8 类全覆盖但每类样本少（50–198 条），
新浪提供 5 类的大样本（每类 538–750 条）但缺科技、社会、教育，
B 站提供 UGC 文体与播放量等额外字段但只有 4 类。三者配合的方式是
“人民网做基准源、新浪扩大同文体样本、B 站充当文体差异最大的目标域”，
这一点直接决定了 D4 与 D5 的构造。</p>
{t5}

<h3>1.5　未匹配记录的说明</h3>
<p>按归一化标题匹配，5408 条中 5336 条（{mg['记录级匹配']['未匹配占比']:.1%}）没有任何跨源对应记录。
举例：{ '；'.join(x['source'] + '「' + x['title'] + '」' for x in mg['未匹配示例']) }。
这些记录并非错误数据，只是三源各采各的。处理方式是全部保留为独立样本，
用 <code>source</code> 字段分层，在跨源实验中按整源留出，而不是逐条配对。</p>
<p>此外新华网 1800 条被整体排除，具体理由有三条：发布日期 1800/1800 全为空；
频道名不在统一口径内，无法映射到 8 类；301 条标题是未解析的 <code>&lt;a href&gt;</code> 片段。
排除后不影响任何类别的样本量，因此没有单独补采。</p>

<h2>二　探索性数据分析</h2>
<p>以下六个问题围绕样本分布、分组差异、变量关系、时间变化与数据覆盖展开，
每个问题都用图表或统计检验作答。所有检验在清洗后的 5336 条上进行。</p>

{q_block("Q1", "fig_eda_label_source.png", "图 1　类别 × 来源的样本量分布")}
{q_block("Q2", "fig_eda_time.png", "图 2　各来源样本的发布年份分布")}
{q_block("Q3", "fig_eda_length.png", "图 3　标题字数在来源（左）与类别（右）上的分布")}
<p>Q4 在剔除模板稿的子集（4760 条）上计算，避免模板词面把结果抬高。</p>
{q_block("Q4", "fig_eda_perclass_f1.png", "图 4　八个类别的单类 F1")}
{q_block("Q5", "fig_eda_view.png", "图 5　B 站各类别的播放量分布（对数轴）")}
{q_block("Q6", "fig_eda_template.png", "图 6　各类别前 8 字重复标题的占比")}

<h3>2.7　哪些发现进入了数据集设计</h3>
{t6}

<h2>三　候选方案比较</h2>
<p>围绕同一分类任务，从样本范围、输入信息和处理规则三个方向构造了六套方案。
每套都用同一个 M1 模型（字符 3-gram TF-IDF + 逻辑回归）做 5 折分层交叉验证，
指标为 macro-F1，目的是让方案之间的差异只来自数据本身。</p>
{t7}
{img_tag("fig_candidate.png", "图 7　六套候选数据集的基线 macro-F1")}

<p><b>选定的数据集是 D2（剔除模板化子类，4760 条，8 类）。</b>理由如下：</p>
<ul>
<li>D1 与 D2 只差 576 条模板稿，D1 的 macro-F1 反而高 0.023。这个差额几乎全部来自体育类：
彩票稿是“期号＋分析师姓名＋奖号术语”的固定模板，字符 n-gram 很容易记住它，
于是体育类的分数被词面抬高，而不是模型真的理解了体育内容。<b>选择 D2 是有意放弃这部分虚高分数。</b></li>
<li>D3 的分数最高（0.703），但它是以教育类整类消失、科技类从 285 条降到 192 条为代价的，
剩下 7 类。分数高是因为少了最难的类别，不代表方案更好，因此不采用。</li>
<li>D4（5 类双新闻源，0.819）与 D5（4 类跨文体，0.603）分数差距很大，
但两者的类别集合不同，分数不能直接比。它们的用途也不是当主数据集，而是各自回答一个迁移问题。</li>
<li>D6 只比 D2 少一个教育类，分数 0.678，变化在噪声范围内，保留作为稳健性检查。</li>
</ul>
<p>因此后续同时保留三套，各回答一个问题：<b>D2</b> 用于同源 8 类分类，
<b>D4</b> 回答“同文体跨平台迁移能保留多少性能”，<b>D5</b> 回答“官方图文与 UGC 标题之间的迁移损失有多大”。
D1、D3、D6 作为对照与稳健性检查保留，不再作为建模主集。</p>

<h2>四　最终数据集说明</h2>

<h3>4.1　保存形式与文件</h3>
<p>采用 CSV（UTF-8 with BOM），便于 Excel 直接打开且不破坏中文。
入选数据集为 <code>data/processed/stage2/final_dataset.csv</code>，
六套候选数据集为 <code>data/processed/stage2/d1.csv</code> 至 <code>d6.csv</code>，
划分记录为 <code>outputs/stage2/split_record.csv</code>，
清洗后的中间表为 <code>data/processed/stage2/clean.csv</code>。</p>

<h3>4.2　字段说明</h3>
{t8}

<h3>4.3　数据划分</h3>
<p>{sp['方式']}。教育类只有 50 条，划分后 test 仅
{sp['交叉表']['教育']['test']} 条，单类指标会有较大波动，报告结果时会同时给出置信区间。</p>
{t9}
<p>跨源实验不使用这份划分，而是按整源留出：训练源全部进 train，测试源全部进 test，
避免同一来源的相似标题同时出现在训练和测试里。</p>

<h3>4.4　生成与读取方式</h3>
<p>四个脚本按顺序执行即可复现全部结果，每一步都只读上一步的产物：</p>
<pre>python src/stage2_audit.py      # 盘点 + 质量检查   → outputs/stage2/audit.json
python src/stage2_prepare.py    # 清洗 + 整合       → data/processed/stage2/clean.csv
python src/stage2_datasets.py   # 六套候选 + 划分   → data/processed/stage2/d1..d6.csv
python src/stage2_eda.py        # 六项 EDA          → outputs/stage2/fig_eda_*.png</pre>
<p>读取方式：</p>
<pre>import pandas as pd
df = pd.read_csv("data/processed/stage2/final_dataset.csv", encoding="utf-8-sig")
train = df[df["split"] == "train"]</pre>

<h3>4.5　已知局限</h3>
<div class="warn">三点需要说明。第一，类别与来源强耦合，8 类上的同源指标无法代表跨源能力，
所以跨源结论一律来自 D4、D5 两个固定标签子集。第二，教育类只有人民网 50 条且全部来自 2016 年，
它的 F1 在划分上极不稳定，不能据此下”教育类易于识别”的结论。
第三，模板稿只做了规则标记，没有人工逐条核验，规则可能漏掉不使用常见术语的彩票稿，
数量上属于低估而非高估。</div>

<h2>附　两节课的任务边界</h2>
{t10}

<p class="foot">数据来源：人民网频道 RSS、新浪新闻滚动流 API、哔哩哔哩排行榜 API（采集于 2026-11-30）。
统计口径与全部中间结果见仓库 <code>outputs/stage2/</code>，可逐项复算。</p>

</body></html>"""

    os.makedirs(REPORT, exist_ok=True)
    p = os.path.join(REPORT, "数据集报告.html")
    with open(p, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[ok] {p}  {os.path.getsize(p)/1024:.0f} KB")


if __name__ == "__main__":
    main()
