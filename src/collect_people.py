# -*- coding: utf-8 -*-
"""数据源一：人民网各频道 RSS。

入口：http://www.people.com.cn/rss/<channel>.xml
采集方式：逐个频道请求 RSS，解析标题、链接、发布时间。
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import fetch, parse_rss, parse_pubdate, save_csv, now_str  # noqa: E402

CHANNELS = {
    "politics": "时政",
    "world": "国际",
    "finance": "经济",
    "sports": "体育",
    "ent": "娱乐",
    "scitech": "科技",
    "edu": "教育",
    "society": "社会",
    "culture": "文化",
    "health": "健康",
}

FIELDS = ["source", "channel", "title", "url", "publish_date", "collect_time"]


def main():
    rows = []
    for ch, cn in CHANNELS.items():
        url = f"http://www.people.com.cn/rss/{ch}.xml"
        r = fetch(url)
        if r is None:
            print(f"[skip] {ch}")
            continue
        items = parse_rss(r.content)
        for title, link, pub in items:
            rows.append({
                "source": "人民网",
                "channel": cn,
                "title": title,
                "url": link,
                "publish_date": parse_pubdate(pub),
                "collect_time": now_str(),
            })
        print(f"[ok] {ch}({cn}) 解析 {len(items)} 条")
        time.sleep(0.8)  # 控制请求频率

    save_csv(rows, "people_raw.csv", FIELDS)


if __name__ == "__main__":
    main()
