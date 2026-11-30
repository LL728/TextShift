# -*- coding: utf-8 -*-
"""备选数据源：新华网各频道 RSS。

入口：http://www.xinhuanet.com/<channel>/*.xml
说明：新华网部分频道（体育、科技）RSS 已下线，返回 404，脚本自动跳过。
重要：实测该 RSS 为 2022-12 的静态存档，最新条目停在 2022-12-14，时效性不合格，
      本仓库保留脚本仅作为“数据源排查”的凭证，建库与建模均未使用。
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import fetch, parse_rss, parse_pubdate, save_csv, now_str  # noqa: E402

CHANNELS = {
    "politics/news_politics": "时政",
    "world/news_world": "国际",
    "fortune/news_fortune": "经济",
    "ent/news_ent": "娱乐",
    "legal/news_legal": "法治",
    "edu/news_edu": "教育",
    "sports/news_sports": "体育",
    "technews/news_technews": "科技",
}

FIELDS = ["source", "channel", "title", "url", "publish_date", "collect_time"]


def main():
    rows = []
    for path, cn in CHANNELS.items():
        url = f"http://www.xinhuanet.com/{path}.xml"
        r = fetch(url, retries=2)
        if r is None:
            print(f"[skip] {cn} ({url})")
            continue
        items = parse_rss(r.content)
        for title, link, pub in items:
            rows.append({
                "source": "新华网",
                "channel": cn,
                "title": title,
                "url": link,
                "publish_date": parse_pubdate(pub),
                "collect_time": now_str(),
            })
        print(f"[ok] {cn} 解析 {len(items)} 条")
        time.sleep(0.8)

    save_csv(rows, "xinhua_raw.csv", FIELDS)


if __name__ == "__main__":
    main()
