#!/usr/bin/env python3
"""生成按地级市分组的中国地方台列表 china-local-by-city.m3u8

从 iptv-search.com 抓取最新频道，用 geo_group 按地级市分组。
抓取失败时保留上次结果。
"""
import html as html_mod
import json
import os
import re
import sys
import time
import urllib.request
import uuid

from geo_group import group_of

SITE = "https://iptv-search.com"
CATEGORY_PATH = "/category/%E4%B8%AD%E5%9B%BD%E5%9C%B0%E6%96%B9%E5%8F%B0"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
FILTER_RE = re.compile(r"VOA|美国之音|自由亚洲|新唐人|希望之声|大纪元", re.IGNORECASE)


def http_get(url, headers=None, timeout=40, retries=3):
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers or HEADERS)
            return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", errors="replace")
        except Exception as e:
            last_err = e
            sys.stderr.write(f"请求失败({attempt + 1}/{retries}): {e}\n")
            if attempt < retries - 1:
                time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{url} -> {last_err}")


def fetch_channels():
    html = http_get(SITE + CATEGORY_PATH)
    m = re.search(r"var channels = (\[.*?\]);", html, re.DOTALL)
    if not m:
        raise RuntimeError("页面中未找到频道数据")
    channels = json.loads(m.group(1))
    seen, uniq = set(), []
    for c in channels:
        h = c.get("hash")
        if not h or h in seen:
            continue
        name = html_mod.unescape((c.get("name") or "").strip())
        if not name or FILTER_RE.search(name):
            continue
        seen.add(h)
        uniq.append({"hash": h, "name": name, "logo": (c.get("logo") or "").strip()})
    return uniq


def get_token(first_hash):
    body = http_get(
        f"{SITE}/api/play/link?hash={first_hash}",
        headers={"X-Fingerprint": uuid.uuid4().hex, "User-Agent": HEADERS["User-Agent"], "Referer": SITE + "/"},
    )
    data = json.loads(body)
    m = re.search(r"/live/fav/([A-Za-z0-9]+)/", data.get("play_link", ""))
    if not data.get("success") or not m:
        raise RuntimeError("获取播放 token 失败")
    return m.group(1)


def main():
    try:
        channels = fetch_channels()
        if not channels:
            raise RuntimeError("未获取到频道")
        token = get_token(channels[0]["hash"])
    except RuntimeError as e:
        if os.path.exists("china-local-by-city.m3u8"):
            print(f"WARN: 数据源暂不可用，保留上次结果。原因: {e}")
            return 0
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "#EXTM3U",
        f"# 中国地方台（按地级市分组），更新时间: {stamp}",
        "# 分组: 频道名提取地名 -> 省·地级市；省级/全国频道 -> 全国/卫视；其余 -> 其他",
    ]
    for c in channels:
        attrs = f'tvg-name="{c["name"]}"'
        if c["logo"]:
            attrs += f' tvg-logo="{c["logo"]}"'
        group = group_of(c["name"])
        lines.append(f'#EXTINF:-1 {attrs} group-title="{group}",{c["name"]}')
        lines.append(f"{SITE}/live/fav/{token}/{c['hash']}")

    content = "\n".join(lines) + "\n"
    for fname in ("china-local-by-city.m3u8", "china-local-by-city.m3u"):
        with open(fname, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"OK: 共 {len(channels)} 个频道写入 china-local-by-city.m3u8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
