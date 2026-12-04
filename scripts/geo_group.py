#!/usr/bin/env python3
"""按地级市给频道分组的工具模块

用 adcodes.csv（编码前2位=省、前4位=地级市）构建「地名 -> 省·地级市」映射，
从频道名提取地名（最长匹配），返回分组名。
"""
import csv
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
ADCODE_CSV = os.path.join(_HERE, "adcodes.csv")

PROVINCES = set(
    "北京 天津 上海 重庆 河北 山西 辽宁 吉林 黑龙江 江苏 浙江 安徽 福建 江西 山东 河南 湖北 湖南 广东 广西 海南 四川 贵州 云南 陕西 甘肃 青海 内蒙古 西藏 宁夏 新疆 香港 澳门 台湾".split()
)
NATIONAL_KW = re.compile(
    r"CCTV|央视|中国|中央|凤凰|优漫|卡酷|金鹰|农林卫视|戏曲|梨园|"
    r"文物宝库|淘剧场|淘电影|爱上4K|欢腾购物|好易购|钱江|之江纪录|"
    r"中国蓝|探索|发现|动物世界|军事|国防",
    re.IGNORECASE,
)
GENERIC_KW = re.compile(
    r"新闻|综合|民生|生活|公共|少儿|影视|综艺|频道|购物|影院|剧场|记录|"
    r"文化|文体|图文|党建|国学|光影|星影|武术|精选|超清|财经|教育|"
    r"科技|旅游|资讯|经典电影|财富天下|数码时代|电视剧",
)
SPECIAL = {
    "临平": ("浙江省", "杭州市"), "可克达拉": ("新疆", "伊犁"),
    "伊犁": ("新疆", "伊犁"), "凉山": ("四川省", "凉山"),
    "丰宁": ("河北省", "承德"), "北川": ("四川省", "绵阳"),
    "前郭": ("吉林省", "松原"), "上视": ("上海", "上海"),
    "横州": ("广西", "南宁"), "延边": ("吉林省", "延边"),
    "伊利": ("内蒙古", "鄂尔多斯"), "双河": ("新疆", "双河"),
    "济铁": ("山东省", "济南"), "之江": ("浙江省", "杭州"),
}
SUFFIXES = sorted(
    ["特别行政区", "维吾尔自治区", "壮族自治区", "回族自治区", "自治区", "自治县", "自治州", "地区", "盟", "市", "县", "区", "旗"],
    key=len, reverse=True,
)

_geo_cache = None


def _clean(s):
    for suf in SUFFIXES:
        if s.endswith(suf) and len(s) > len(suf) + 1:
            return s[: -len(suf)]
    return s


def _build():
    global _geo_cache
    if _geo_cache is not None:
        return _geo_cache
    rows = list(csv.DictReader(open(ADCODE_CSV, encoding="utf-8")))
    by_code = {r["adcode"]: r["name"] for r in rows}
    geo = {}
    for r in rows:
        code, name = r["adcode"], r["name"]
        if len(code) != 12:
            continue
        province = by_code.get(code[:2] + "0000000000")
        city = by_code.get(code[:4] + "00000000")
        if not province or not city:
            continue
        prov, city_c, name_c = _clean(province), _clean(city), _clean(name)
        if len(city_c) >= 2 and city_c not in geo:
            geo[city_c] = (prov, city_c)
        if len(name_c) >= 2 and name_c not in geo:
            geo[name_c] = (prov, city_c)
    geo.update(SPECIAL)
    _geo_cache = (geo, sorted(geo.keys(), key=lambda k: -len(k)))
    return _geo_cache


def group_of(name):
    """给定频道名，返回分组字符串"""
    geo, keys = _build()
    s = re.sub(r"^[iI]\s*", "", name)
    m = re.match(r"^[【\[]([^】\]]+)[】\]]", s)
    if m:
        inner = m.group(1)
        for key in keys:
            if inner.startswith(key):
                prov, city = geo[key]
                return f"{prov}·{city}"
        s = s[m.end():].strip()
    for cand in (s, name):
        for key in keys:
            if cand.startswith(key):
                prov, city = geo[key]
                return f"{prov}·{city}"
    if NATIONAL_KW.search(name) or any(name.startswith(p) for p in PROVINCES):
        return "全国/卫视"
    if GENERIC_KW.search(name):
        return "全国/通用频道"
    return "其他/未识别"
