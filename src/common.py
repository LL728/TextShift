# -*- coding: utf-8 -*-
"""采集脚本公共工具：带重试的请求、RSS 解析、CSV 落盘。"""
import csv
import os
import time
import datetime as dt
import xml.etree.ElementTree as ET

import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "data", "raw")
PROC_DIR = os.path.join(ROOT, "data", "processed")
OUT_DIR = os.path.join(ROOT, "outputs")


def fetch(url, headers=None, retries=3, timeout=20, backoff=2.0):
    """GET 请求，失败重试；返回 Response。全部失败返回 None。"""
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    for i in range(retries):
        try:
            r = requests.get(url, headers=h, timeout=timeout)
            if r.status_code == 200:
                return r
            print(f"[warn] {url} -> HTTP {r.status_code}")
        except Exception as e:  # 网络异常统一重试
            print(f"[warn] {url} -> {type(e).__name__}")
        time.sleep(backoff * (i + 1))
    return None


def parse_rss(xml_bytes):
    """解析 RSS2.0，返回 [(title, link, pubdate_str), ...]"""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as e:
        print(f"[warn] RSS 解析失败: {e}")
        return []
    rows = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if title:
            rows.append((title, link, pub))
    return rows


def parse_pubdate(s):
    """把 RSS 的 pubDate 统一成 YYYY-MM-DD；失败返回空串。"""
    if not s:
        return ""
    for fmt in ("%a, %d %b %Y %H:%M:%S %Z", "%a, %d %b %Y %H:%M:%S %z",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d", "%Y/%m/%d", "%d %b %Y"):
        try:
            return dt.datetime.strptime(s.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def save_csv(rows, filename, fields):
    """rows 为 dict 列表，按 fields 顺序写 CSV（utf-8-sig，Excel 可直接打开）。"""
    os.makedirs(RAW_DIR, exist_ok=True)
    path = os.path.join(RAW_DIR, filename)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})
    print(f"[ok] 写入 {path}，共 {len(rows)} 条")
    return path


def now_str():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
