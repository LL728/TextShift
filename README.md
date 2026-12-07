# TextShift · 跨平台中文短文本主题分类与跨源泛化

《机器学习项目实战》课程项目的代码、数据与实验结果，覆盖阶段一（开题）与阶段二（数据集）。
研究的问题不是"能不能给一句话打主题标签"，而是**在一个平台训练的模型迁移到另一个平台会掉多少分、为什么掉、怎么补**。

仓库地址：https://github.com/LL728/TextShift

三个数据源：人民网频道 RSS、新浪新闻滚动流 API、哔哩哔哩排行榜 API。
统一标签 8 类：时政 / 国际 / 经济 / 体育 / 娱乐 / 科技 / 教育 / 社会。

## 阶段划分（先看这里）

本项目按课程两次实践指南分期：

| 阶段 | 对应指南 | 内容 | 状态 |
| --- | --- | --- | --- |
| 阶段一 | 《实践指南（一）》 | 选题论证、三源真实数据采集、基线实验、开题报告 | 已完成 |
| 阶段二 | 《实践指南（二）》 | 数据盘点与清洗、多源整合、六项 EDA、六套候选数据集、数据集报告 | 已完成 |

逐文件的归属、指南条目对照、遗留问题，见 [`阶段说明.md`](阶段说明.md)。

- 阶段一的代码是 `collect_*.py` / `build_dataset.py` / `baseline.py`，数据产物是 `data/processed/dataset.csv`，结果在 `outputs/metrics.json`。
- 阶段二的代码是 `src/stage2_*.py` / `src/make_report_stage2.py`，数据产物是 `data/processed/stage2/`，结果在 `outputs/stage2/`。

## 主要结果（阶段一 · 开题阶段，已实际跑通）

| 实验 | 结果（macro-F1） |
| --- | --- |
| 新浪新闻同源 5 折（5 类，n=3533） | 0.878（字符 n-gram + LR） |
| 人民网同源 5 折（8 类，n=910） | 0.635 |
| 哔哩哔哩同源 5 折（4 类，n=893） | 0.544 |
| 人民网 → 新浪新闻（5 类） | 0.475，比测试源同源低 **0.40** |
| 新浪新闻 → 人民网（5 类） | 0.350，比测试源同源低 **0.36** |
| 人民网 → 哔哩哔哩（4 类） | 0.370，比测试源同源低 0.17 |

两条稳定结论：

1. 字符 n-gram 特征在全部对照中优于 jieba 分词词级特征（约 0.1–0.25）；
2. 跨源掉点是真实的，且**分布对齐比训练样本量更关键**——3533 条的新浪迁移到人民网只有 0.350。

## 阶段二 · 数据集阶段的主要结论

原始三源 5408 条，清洗后 5336 条，与阶段一的 `dataset.csv` 完全一致（同一套规则复算得到同一个数）。

| 检查项 | 结果 |
| --- | --- |
| 跨源标题匹配（归一化后） | **0 组**，三源无任何同一内容，只能纵向并集，不能横向 join |
| 频道→8 类标签映射 | 25 / 25 个频道组合全部命中 |
| 模板化噪声 | 检出 576 条彩票预测稿，占新浪体育 76.8% |
| 未入选数据源 | 新华网 1800 条：日期 100% 缺失、频道无法映射、301 条标题混入 `<a href>` |

六套候选数据集（同一 M1 模型、5 折 macro-F1）：

| 编号 | 方案 | 样本数 | 类别 | macro-F1 |
| --- | --- | --- | --- | --- |
| D1 | 全量并集（阶段一现状） | 5336 | 8 | 0.690 |
| **D2** | **剔除模板稿（入选）** | **4760** | **8** | **0.667** |
| D3 | 统一时间窗 ≥2024 | 5031 | 7 | 0.703 |
| D4 | 固定 5 类·新闻双源 | 3539 | 5 | 0.819 |
| D5 | 固定 4 类·跨文体 | 1468 | 4 | 0.603 |
| D6 | 去除单源小类 | 4710 | 7 | 0.678 |

选定 **D2**：D1 高出的 0.023 几乎全部来自体育类的固定模板词面，属于虚高；D3 虽高 0.036，
但以教育类整类消失、科技类由 285 条降到 192 条为代价，不采用。D4、D5 作为跨源评估子集保留，
分别回答"同文体跨平台迁移"和"跨文体迁移"。

## 阶段二 · 数据集的使用方式

```python
import pandas as pd

# 入选数据集（4760 条，8 类，含 split 列）
df = pd.read_csv("data/processed/stage2/final_dataset.csv", encoding="utf-8-sig")
train = df[df["split"] == "train"]      # 3332
dev   = df[df["split"] == "dev"]        # 714
test  = df[df["split"] == "test"]       # 714

# 六套候选数据集
d2 = pd.read_csv("data/processed/stage2/d2.csv", encoding="utf-8-sig")
```

`final_dataset.csv` 的字段：`source`（来源）、`channel`（原始频道）、`label`（统一 8 类标签）、
`title`（清洗后标题，模型唯一输入）、`n_chars`（字数）、`publish_date`（日期）、
`url`（原文链接）、`split`（train/dev/test）。

划分方式为按标签分层的 70/15/15（random_state=42），逐类记录见 `outputs/stage2/split_record.csv`。
跨源实验不按此划分，改为整源留出：训练源全部进 train，测试源全部进 test。

## 环境

```
Python 3.13
pip install requests pandas numpy scikit-learn matplotlib jieba beautifulsoup4 lxml python-docx
```

## 目录

```
.
├── src/
│   ├── common.py            # 带重试请求、RSS 解析、日期归一、CSV 落盘
│   ├── collect_people.py    # 阶段一·源一：人民网 10 个频道 RSS
│   ├── collect_sina.py      # 阶段一·源二：新浪新闻滚动流 API，5 个栏目 × 15 页
│   ├── collect_bilibili.py  # 阶段一·源三：哔哩哔哩排行榜 API，10 个分区
│   ├── collect_xinhua.py    # 备选源：新华网 RSS（返回 2022 年存档，已弃用）
│   ├── build_dataset.py     # 阶段一：合并、清洗、去重、标签映射
│   ├── eda.py               # 阶段一：类别分布、长度分布
│   ├── baseline.py          # 阶段一：5 个模型 × 同源 CV / 固定标签 CV / 跨源迁移
│   ├── make_report.py       # 阶段一：模板 + 图表 -> 单文件 HTML 报告
│   ├── stage2_audit.py      # 阶段二·步骤1：盘点原始数据 + 质量检查
│   ├── stage2_prepare.py    # 阶段二·步骤2-3：清洗规则落地 + 多源整合与匹配核查
│   ├── stage2_datasets.py   # 阶段二·步骤5-7：六套候选数据集 + 比较 + 划分
│   ├── stage2_eda.py        # 阶段二·步骤4：六项探索性分析
│   ├── make_report_stage2.py# 阶段二：数据集报告 HTML 生成
│   └── html2docx.py         # HTML 报告 -> Word（表格、图表、链接重建）
├── data/
│   ├── raw/                 # 四个来源的原始采集结果（未修改）
│   └── processed/
│       ├── dataset.csv      # 阶段一：5336 条、8 类标注数据
│       ├── sample_preview.csv  # 17 行样例
│       ├── README.md        # 字段说明与重建步骤
│       └── stage2/          # 阶段二：clean.csv / d1–d6.csv / final_dataset.csv
├── outputs/
│   ├── metrics.json         # 阶段一：CV 与跨源指标
│   ├── fig_*.png            # 阶段一：5 张图
│   └── stage2/              # 阶段二：audit.json 等 11 个中间结果、7 张图、split_record.csv
├── 阶段说明.md              # 各阶段内容归属与指南条目对照
└── README.md
```

## 复现步骤

阶段一（采集是实时的，重跑会拿到另一批条目）：

```powershell
python src/collect_people.py      # ~950 条
python src/collect_sina.py        # ~3500 条（按 2024-01-01 截断）
python src/collect_bilibili.py    # ~900 条
python src/build_dataset.py       # 清洗、去重、映射 -> data/processed/dataset.csv
python src/eda.py                 # 出图 1、图 2
python src/baseline.py            # 出表 5–7 与图 3、4、5，写 outputs/metrics.json
python src/make_report.py         # 生成 HTML 报告（需 report/report_template.html）
python src/html2docx.py           # 生成 Word 报告
```

阶段二（只读 `data/raw/` 与阶段一产物，不联网，结果完全可复现）：

```powershell
python src/stage2_audit.py      # 盘点 + 质量检查   -> outputs/stage2/audit.json
python src/stage2_prepare.py    # 清洗 + 整合       -> data/processed/stage2/clean.csv
python src/stage2_datasets.py   # 六套候选 + 划分   -> data/processed/stage2/d1..d6.csv
python src/stage2_eda.py        # 六项 EDA          -> outputs/stage2/fig_eda_*.png
python src/make_report_stage2.py                       # 生成数据集报告 HTML
python src/html2docx.py "report/数据集报告.html" "report/数据集报告.docx"
```

四个 stage2 脚本按顺序执行，每一步只读上一步的产物。随机种子固定为 42。

注意：阶段一三个源都是动态列表（滚动流、排行榜），今天重跑会拿到另一批条目，样本数不会恰好等于 5336，指标也会有浮动——仓库里的 `dataset.csv` 与 `outputs/` 是本次采集与实验的固定快照，可直接用于复核结论。阶段二基于这份快照，重跑必然得到相同的 5336 / 4760。

## 数据说明

`data/processed/dataset.csv` 为完整建模数据（5336 条）。`data/raw/` 保留原始采集结果，未做修改，清洗过程另存，便于逐条复核。

## 标签口径

21 个原始栏目到 8 个统一标签的映射表写在 src/build_dataset.py 的 LABEL_MAP 常量里，可直接核对。B 站分区按内容语义并入：音乐/游戏/电影/舞蹈 → 娱乐，科技/知识 → 科技，运动 → 体育，生活/美食 → 社会。

## 未纳入仓库的文件

- `report/report_template.html`：阶段一报告模板；
- `report/开题报告.html`、`report/开题报告.docx`：阶段一开题报告成品；
- `report/数据集报告.html`、`report/数据集报告.docx`：阶段二数据集报告成品。

以上均按要求单独提交，已在 `.gitignore` 中排除，仓库里只有可复现的代码与数据。

## 已知问题

- 标签是弱标签：来自平台栏目归属而非人工判读，存在串味。阶段二已量化其中一类——新浪体育频道 750 条里有 576 条（76.8%）是"××期×××双色球预测奖号：××分析"式的批量模板稿，字符 n-gram 会学到期号和人名；
- 三个来源存档时间跨度不一致（人民网 2016–2025，新浪 2024–2026，B 站 2017–2025）。阶段二实测：按 2024-01-01 裁时间窗会让教育类整类消失、人民网科技类只剩 7 条，故不做时间对齐；
- 类别严重不平衡：娱乐 1160 条 vs 教育 50 条，且教育类只来自人民网、全部发布在 2016 年；
- 类别与来源强耦合：科技、社会两类没有新浪样本，教育只来自人民网，8 类上的同源指标不能代表跨源能力，跨源结论一律来自 D4、D5 两个固定标签子集；
- 跨源实验的类别集合逐对不同（2/4/5 类），macro-F1 只能在同一类别集合内比较。
