# TextShift · 跨平台中文短文本主题分类与跨源泛化

《机器学习项目实战》课程项目的开题阶段代码、数据与实验结果。
研究的问题不是"能不能给一句话打主题标签"，而是**在一个平台训练的模型迁移到另一个平台会掉多少分、为什么掉、怎么补**。

仓库地址：https://github.com/LL728/TextShift

三个数据源：人民网频道 RSS、新浪新闻滚动流 API、哔哩哔哩排行榜 API。
统一标签 8 类：时政 / 国际 / 经济 / 体育 / 娱乐 / 科技 / 教育 / 社会。

## 主要结果（已实际跑通，非计划值）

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
│   ├── collect_people.py    # 源一：人民网 10 个频道 RSS
│   ├── collect_sina.py      # 源二：新浪新闻滚动流 API，5 个栏目 × 15 页
│   ├── collect_bilibili.py  # 源三：哔哩哔哩排行榜 API，10 个分区
│   ├── collect_xinhua.py    # 备选源：新华网 RSS（返回 2022 年存档，已弃用）
│   ├── build_dataset.py     # 合并、清洗、去重、标签映射
│   ├── eda.py               # 类别分布、长度分布
│   ├── baseline.py          # 5 个模型 × 同源 CV / 固定标签 CV / 跨源迁移
│   ├── make_report.py       # 模板 + 图表 -> 单文件 HTML 报告
│   └── html2docx.py         # HTML 报告 -> Word（表格、图表、链接重建）
├── data/
│   ├── raw/                 # 三个来源的原始采集结果
│   └── processed/
│       ├── dataset.csv      # 5336 条、8 类标注数据
│       ├── sample_preview.csv  # 17 行样例
│       └── README.md        # 字段说明与重建步骤
├── outputs/                 # 5 张图、metrics.json、eda_stats.json
└── README.md
```

## 复现步骤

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

随机种子固定为 42。注意：三个源都是动态列表（滚动流、排行榜），今天重跑会拿到另一批条目，样本数不会恰好等于 5336，指标也会有浮动——仓库里的 `dataset.csv` 与 `outputs/` 是本次采集与实验的固定快照，可直接用于复核结论。

## 数据说明

`data/processed/dataset.csv` 为完整建模数据（5336 条）。`data/raw/` 保留原始采集结果，未做修改，清洗过程另存，便于逐条复核。

## 标签口径

21 个原始栏目到 8 个统一标签的映射表写在 src/build_dataset.py 的 LABEL_MAP 常量里，可直接核对。B 站分区按内容语义并入：音乐/游戏/电影/舞蹈 → 娱乐，科技/知识 → 科技，运动 → 体育，生活/美食 → 社会。

## 未纳入仓库的文件

- `report/report_template.html`：报告模板；
- `report/开题报告.html`、`report/开题报告.docx`：开题报告成品。

三者按要求留在本地，已在 `.gitignore` 中排除。

## 已知问题（详见报告第六节）

- 标签是弱标签：来自平台栏目归属而非人工判读，存在串味（人民网娱乐频道混入政策稿、B 站"知识"分区混入探险视频），噪声率尚未量化；
- 三个来源存档时间跨度不一致（人民网最早到 2016 年，新浪集中在 2024–2026 年，B 站 2017–2025 年），跨源差异里混入了时间漂移；
- 类别严重不平衡：娱乐 1160 条 vs 教育 50 条，且教育类只来自人民网；
- 跨源实验的类别集合逐对不同（2/4/5 类），macro-F1 只能在同一类别集合内比较。
