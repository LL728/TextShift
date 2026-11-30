# -*- coding: utf-8 -*-
"""数据源三：哔哩哔哩排行榜 API（分区维度）。

入口：https://api.bilibili.com/x/web-interface/ranking/v2?rid=<分区id>&type=all
采集方式：按分区 rid 请求排行榜，返回标题、UP 主、播放量、二级分区名。
注意：仅采集标题与统计字段，不含用户信息，请求间隔 1s。
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import fetch, save_csv, now_str  # noqa: E402

# rid -> 一级分区名（用于人工核对，标签以接口返回的 tname 为准）
RIDS = {
    3: "音乐",
    4: "游戏",
    5: "娱乐",
    23: "电影",
    36: "知识",
    129: "舞蹈",
    160: "生活",
    188: "科技",
    211: "美食",
    234: "运动",
}

FIELDS = ["source", "channel", "sub_channel", "title", "url",
          "uploader", "view", "publish_date", "collect_time"]


def main():
    rows = []
    headers = {"Referer": "https://www.bilibili.com/"}
    for rid, cn in RIDS.items():
        url = f"https://api.bilibili.com/x/web-interface/ranking/v2?rid={rid}&type=all"
        r = fetch(url, headers=headers)
        if r is None:
            print(f"[skip] rid={rid}")
            continue
        try:
            data = r.json().get("data") or {}
        except ValueError:
            print(f"[skip] rid={rid} JSON 解析失败")
            continue
        lst = data.get("list") or []
        for v in lst:
            pub = time.strftime("%Y-%m-%d", time.localtime(v.get("pubdate", 0)))
            rows.append({
                "source": "哔哩哔哩",
                "channel": cn,
                "sub_channel": v.get("tname", ""),
                "title": (v.get("title") or "").strip(),
                "url": v.get("short_link_v2") or f"https://www.bilibili.com/video/{v.get('bvid', '')}",
                "uploader": v.get("owner", {}).get("name", ""),
                "view": v.get("stat", {}).get("view", ""),
                "publish_date": pub,
                "collect_time": now_str(),
            })
        print(f"[ok] {cn}(rid={rid}) 取到 {len(lst)} 条")
        time.sleep(1.0)

    save_csv(rows, "bilibili_raw.csv", FIELDS)


if __name__ == "__main__":
    main()
