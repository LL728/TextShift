# TextShift · 跨平台中文短文本主题分类与跨源泛化

《机器学习项目实战》课程项目的开题阶段代码、数据样例与实验结果。
研究的问题不是"能不能给一句话打主题标签"，而是**在一个平台训练的模型迁移到另一个平台会掉多少分、为什么掉、怎么补**。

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
pip install requests pandas numpy scikit-learn matplotlib jieba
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
│   └── make_report.py       # 用模板 + 图表生成单文件 HTML 报告
├── report/report_template.html   # 报告模板（占位符 {{IMG:xxx.png}}）
├── data/processed/sample_200.csv # 分层抽样的 200 条数据样例（8 类各 25 条）
└── outputs/                      # 运行脚本后生成图表与 metrics.json
```

## 数据说明

仓库不含完整数据集：原始采集约 1.2 MB CSV、清洗后 dataset.csv 845 KB，体积超出直接提交的范围，因此只保留 data/processed/sample_200.csv（每类 25 条，字段与正式数据完全一致）。

要得到完整数据集，按顺序运行三条采集脚本即可（约 3 分钟，总计 5400 余条）：

```powershell
python src/collect_people.py      # ~950 条
python src/collect_sina.py        # ~3500 条
python src/collect_bilibili.py    # ~900 条
python src/build_dataset.py       # 清洗、去重、映射 -> data/processed/dataset.csv
```

然后：

```powershell
python src/eda.py                 # 出图 1、图 2
python src/baseline.py            # 出表 5–7 与图 3、4、5，写 outputs/metrics.json
python src/make_report.py         # 生成单文件 HTML 报告（图片以 base64 内嵌）
```

随机种子固定为 42，重跑结果一致（并行浮点顺序可能带来 ±0.005 波动）。

## 标签口径

21 个原始栏目到 8 个统一标签的映射表写在 src/build_dataset.py 的 LABEL_MAP 常量里，可直接核对。B 站分区按内容语义并入：音乐/游戏/电影/舞蹈 → 娱乐，科技/知识 → 科技，运动 → 体育，生活/美食 → 社会。

## 已知问题（详见报告的第六节）

- 标签是弱标签：来自平台栏目归属而非人工判读，存在串味（人民网娱乐频道混入政策稿、B 站"知识"分区混入探险视频），噪声率尚未量化；
- 三个来源存档时间跨度不一致（人民网最早到 2016 年，新浪集中在 2024–2026 年，B 站 2017–2025 年），跨源差异里混入了时间漂移；
- 类别严重不平衡：娱乐 1160 条 vs 教育 50 条，且教育类只来自人民网；
- 跨源实验的类别集合逐对不同（2/4/5 类），macro-F1 只能在同一类别集合内比较。
