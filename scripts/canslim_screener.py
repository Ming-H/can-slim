#!/usr/bin/env python3
"""CAN SLIM 七要素全量取数 v2.0 — 直接调问财API, 忠实原书."""
import argparse, json, os, secrets, time, urllib.request

IW_URL = "https://openapi.iwencai.com/v1/query2data"

def ask(query, limit=5):
    key = os.environ.get("IWENCAI_API_KEY", "")
    if not key:
        return {}
    body = json.dumps({"query": query, "perpage": limit, "page": 1}).encode()
    req = urllib.request.Request(IW_URL, data=body, headers={
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
        "X-Claw-Call-Type": "normal",
        "X-Claw-Skill-Id": "hithink-finance-query",
        "X-Claw-Skill-Version": "1.0.0",
        "X-Claw-Plugin-Id": "none",
        "X-Claw-Plugin-Version": "none",
        "X-Claw-Trace-Id": secrets.token_hex(32)})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
        datas = d.get("datas") or []
        return datas[0] if datas else {}
    except Exception:
        return {}

def gv(row, *kws):
    if not row:
        return None
    for k, v in row.items():
        for kw in kws:
            if kw in str(k):
                try:
                    return round(float(str(v).replace(",", "").replace("%", "").strip()), 2)
                except (TypeError, ValueError):
                    return str(v)[:30]
    return None

def fetch_all(stock):
    t = {}
    r = ask(stock + "最近一季每股收益同比增长率 最近一季营业收入同比增长率")
    t["C"] = {"eps_yoy": gv(r, "每股收益同比增长"), "rev_yoy": gv(r, "营业收入同比增长")}
    time.sleep(0.3)
    r = ask(stock + "最近一季归母净利润同比增长率")
    t["C"]["np_yoy"] = gv(r, "归母净利润同比增长")
    time.sleep(0.3)

    r = ask(stock + "近三年净利润复合增长率 ROE")
    t["A"] = {"np_3y_cagr": gv(r, "复合增长率"), "roe": gv(r, "ROE", "净资产收益率")}
    time.sleep(0.3)
    r = ask(stock + "每股经营现金流量 基本每股收益")
    t["A"]["ocf_per_share"] = gv(r, "经营现金流")
    t["A"]["eps"] = gv(r, "基本每股收益")
    time.sleep(0.3)

    r = ask(stock + "52周最高价 最新价")
    hi = gv(r, "最高价")
    px = gv(r, "最新价")
    t["N"] = {"hi_52w": hi, "price": px, "from_high_pct": round((px/hi-1)*100,1) if hi and px and hi>0 else None}
    time.sleep(0.3)

    r = ask(stock + "量比 换手率 流通市值")
    t["S"] = {"volume_ratio": gv(r, "量比"), "turnover": gv(r, "换手率"), "float_mcap": gv(r, "流通市值")}
    time.sleep(0.3)
    r = ask(stock + "资产负债率")
    t["S"]["debt_ratio"] = gv(r, "资产负债率")
    time.sleep(0.3)

    r = ask(stock + "近6个月涨跌幅")
    t["L"] = {"pct_6m": gv(r, "涨跌幅")}
    time.sleep(0.3)

    r = ask(stock + "主力资金近5日净流入 机构持股占流通股比例")
    t["I"] = {"main_inflow_5d": gv(r, "主力资金"), "inst_pct": gv(r, "机构持股")}
    time.sleep(0.3)
    r = ask(stock + "机构持股家数 基金持股家数")
    t["I"]["inst_count"] = gv(r, "机构家数", "持股机构")
    t["I"]["fund_count"] = gv(r, "基金家数", "持股基金")
    time.sleep(0.3)

    r = ask("上证指数 近20日涨跌幅")
    t["M"] = {"sh_20d": gv(r, "涨跌幅")}
    time.sleep(0.3)
    r = ask("创业板指 近20日涨跌幅")
    t["M"]["cyb_20d"] = gv(r, "涨跌幅")
    return t

STANDARDS = [
    ("C", "当季EPS同比", "+25%起(40%+更佳), 营收同步≥25%"),
    ("A", "年度收益增长", "3年EPS复合+25% / ROE≥17% / 现金流≥EPS"),
    ("N", "新催化/新高", "新产品/新景气/创52周新高"),
    ("S", "供需", "放量突破/缩量回调/流通适中/低负债"),
    ("L", "领涨强度", "RS≥80(用近6月涨幅百分位近似)"),
    ("I", "机构持仓", "多家机构持有且近期增持"),
    ("M", "大盘方向", "确认上升市才买(总开关)"),
]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    for stock in args.tickers.split(","):
        stock = stock.strip()
        if not stock:
            continue
        t = fetch_all(stock)
        print("\n### " + stock + " CAN SLIM 七要素体检\n")
        print("| 要素 | 欧奈尔标准 | 实际值 |")
        print("|---|---|---|")
        for e, name, std in STANDARDS:
            d = t.get(e, {})
            parts = [k + "=" + str(v) for k, v in d.items() if v is not None]
            actual = "; ".join(parts) if parts else "数据缺失"
            print("| **" + e + " " + name + "** | " + std + " | " + actual + " |")
        print("\n> 打分由Claude按七要素标准综合判断\n")
        if args.json:
            print(json.dumps(t, ensure_ascii=False, indent=2))
