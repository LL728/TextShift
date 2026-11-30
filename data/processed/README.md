# data/processed 目录说明

本目录不存放完整数据集。原因：合并后的 `dataset.csv`（5336 条，约 845 KB）及 `data/raw/*.csv`（原始约 1.2 MB）超出本次上传通道（GitHub MCP 文本接口）的单文件容量，无法随仓库推送。

## 当前文件

- `sample_preview.csv`：17 行样例，三源 × 8 类均有覆盖，用于展示字段结构。该文件逐行与本地 `dataset.csv` 比对过，标题、标签、字数、日期、URL 完全一致。

## 字段

| 字段 | 含义 |
| --- | --- |
| source | 数据来源（人民网 / 新浪新闻 / 哔哩哔哩） |
| channel | 原站栏目或 B 站分区 |
| label | 统一后的 8 类主题标签 |
| title | 标题原文（已去 HTML 实体与多余空白） |
| n_chars | 标题字符数（含标点） |
| publish_date | 发布时间（新浪为滚动流日期，B 站由 pubdate 转换） |
| url | 原文链接 |

## 如何重建完整数据

在本机依次执行（需联网，间隔已内置）：

```bash
python src/collect_people.py     # 人民网 RSS，10 频道
python src/collect_sina.py       # 新浪滚动流 API，5 个 lid
python src/collect_bilibili.py   # B 站排行榜 API，10 个分区
python src/build_dataset.py      # 合并、映射标签、清洗去重 -> dataset.csv
```

注：采集结果会随时间变化（排行榜与滚动流是动态列表），重建的样本数不会与报告中完全一致。
