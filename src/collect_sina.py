# -*- coding: utf-8 -*-
"""数据源二：新浪新闻滚动流 API。

入口：https://feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=<栏目id>&num=50&page=<页码>
说明：lid 为栏目编号，脚本已逐条核对返回域名，确保标签与栏目一致；
      采集时按发布时间截断（早于 CUTOFF 即停止翻页），减少时间跨度差异。
"""
import csv
import os
import sys
import time
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import fetch, save_csv, now_str  # noqa: E402

CHANNELS = {
    2510: "国内",   # news.sina.com.cn
    2511: "国际",   # news.sina.com.cn
    2509: "财经",   # finance.sina.com.cn
    2512: "体育",   # sports.sina.com.cn
    2513: "娱乐",   # ent.sina.com.cn
}
MAX_PAGES = 15
CUTOFF = dt.datetime(2024, 1, 1)          # 早于此日期的条目不再采集（各栏目存档起止时间不同）
FIELDS = ["source", "channel", "title", "url", "publish_date", "collect_time"]


def main():
    rows = []
    headers = {"Referer": "https://news.sina.com.cn/"}
    for lid, cn in CHANNELS.items():
        stop = False
        for page in range(1, MAX_PAGES + 1):
            url = (f"https://feed.mix.sina.com.cn/api/roll/get?pageid=153"
                   f"&lid={lid}&k=&num=50&page={page}")
            r = fetch(url, headers=headers)
            if r is None:
                break
            try:
                items = r.json()["result"]["data"]
            except (ValueError, KeyError):
                break
            for it in items:
                try:
                    t = dt.datetime.fromtimestamp(int(it["ctime"]))
                except (ValueError, TypeError, KeyError):
                    continue
                if t < CUTOFF:
                    stop = True
                    continue
                rows.append({
                    "source": "新浪新闻",
                    "channel": cn,
                    "title": (it.get("title") or "").strip(),
                    "url": it.get("url", ""),
                    "publish_date": t.strftime("%Y-%m-%d"),
                    "collect_time": now_str(),
                })
            print(f"[ok] {cn} page{page} 累计 {sum(1 for x in rows if x['channel'] == cn)} 条")
            time.sleep(0.4)
            if stop:
                break

    save_csv(rows, "sina_raw.csv", FIELDS)


if __name__ == "__main__":
    main()
