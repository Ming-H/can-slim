#!/usr/bin/env python3
"""CAN SLIM v3.0 — I要素忠实原书: 十大流通股东按欧奈尔口径逐席分类."""
import argparse, json, os, secrets, time, urllib.request

IW_URL = "https://openapi.iwencai.com/v1/query2data"

def ask(query, limit=5):
    key = os.environ.get("IWENCAI_API_KEY", "")
    if not key: return {}
    body = json.dumps({"query": query, "perpage": limit, "page": 1}).encode()
    req = urllib.request.Request(IW_URL, data=body, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json",
        "X-Claw-Call-Type": "normal", "X-Claw-Skill-Id": "hithink-finance-query",
        "X-Claw-Skill-Version": "1.0.0", "X-Claw-Plugin-Id": "none",
        "X-Claw-Plugin-Version": "none", "X-Claw-Trace-Id": secrets.token_hex(32)})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
        datas = d.get("datas") or []
        return datas[0] if datas else {}
    except: return {}

def gv(row, *kws):
    if not row: return None
    for k, v in row.items():
        for kw in kws:
            if kw in str(k):
                try: return round(float(str(v).replace(",","").replace("%","").strip()), 2)
                except (TypeError, ValueError): return str(v)[:30]
    return None

def classify_holder(name, htype):
    n, t = str(name), str(htype)
    if "社保" in n or "社保" in t:
        return "social_security", "社保(≈pension)"
    if "私募" in n or "私募" in t:
        return "private_fund", "私募(不在原书范畴)"
    if "证券投资基金" in t or ("基金" in n and any(b in n for b in ["银行","证券","资产管理"])):
        return "mutual_fund", "公募基金"
    if "保险" in t or any(k in n for k in ["保险","人寿","国寿","泰康"]):
        return "insurance", "保险"
    if "香港中央结算" in n:
        return "northbound", "北向汇总(非单一机构)"
    if "个人" in t or "自然人" in t:
        return "individual", "个人"
    if any(k in t for k in ["基金","证券投资"]):
        return "mutual_fund", "公募基金"
    return "other", "其他"

def fetch_top10(code):
    sym = ("SH" if str(code).startswith("6") else "SZ") + str(code)
    url = "https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/PageAjax?code=" + sym
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        d = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
    except: return {"error": "emweb API failed"}
    holders = d.get("sdltgd") or []
    if not holders: return {"error": "no data"}
    end_date = (holders[0].get("END_DATE") or "")[:10]
    details, stats, pct = [], {}, {}
    for h in holders:
        name = h.get("HOLDER_NAME",""); htype = h.get("HOLDER_TYPE","")
        ratio = h.get("FREE_HOLDNUM_RATIO",0) or 0; rank = h.get("HOLDER_RANK","")
        cat, label = classify_holder(name, htype)
        stats[cat] = stats.get(cat,0) + 1; pct[cat] = pct.get(cat,0) + ratio
        details.append({"rank":rank,"name":name,"type":htype,"ratio":round(ratio,2),"cat":cat,"label":label})
    oneil = stats.get("mutual_fund",0) + stats.get("social_security",0) + stats.get("insurance",0)
    oneil_pct = round(pct.get("mutual_fund",0)+pct.get("social_security",0)+pct.get("insurance",0), 2)
    return {"end_date":end_date, "oneil_count":oneil, "oneil_pct":oneil_pct,
            "detail_count":stats, "detail_pct":{k:round(v,2) for k,v in pct.items() if v>0},
            "holders":details}

def fetch_basics(stock):
    t = {}
    r = ask(stock + "最近一季每股收益同比增长率 最近一季营业收入同比增长率")
    t["C"] = {"eps_yoy": gv(r,"每股收益同比增长"), "rev_yoy": gv(r,"营业收入同比增长")}
    time.sleep(0.3)
    r = ask(stock + "最近一季归母净利润同比增长率")
    t["C"]["np_yoy"] = gv(r,"归母净利润同比增长"); time.sleep(0.3)
    r = ask(stock + "近三年净利润复合增长率 ROE")
    t["A"] = {"np_3y_cagr": gv(r,"复合增长率"), "roe": gv(r,"ROE","净资产收益率")}; time.sleep(0.3)
    r = ask(stock + "每股经营现金流量 基本每股收益")
    t["A"]["ocf_per_share"] = gv(r,"经营现金流"); t["A"]["eps"] = gv(r,"基本每股收益"); time.sleep(0.3)
    r = ask(stock + "52周最高价 最新价")
    hi = gv(r,"最高价"); px = gv(r,"最新价")
    t["N"] = {"hi_52w":hi, "price":px, "from_high_pct":round((px/hi-1)*100,1) if hi and px and hi>0 else None}; time.sleep(0.3)
    r = ask(stock + "量比 换手率 流通市值")
    t["S"] = {"volume_ratio":gv(r,"量比"), "turnover":gv(r,"换手率"), "float_mcap":gv(r,"流通市值")}; time.sleep(0.3)
    r = ask(stock + "资产负债率")
    t["S"]["debt_ratio"] = gv(r,"资产负债率"); time.sleep(0.3)
    r = ask(stock + "近6个月涨跌幅")
    t["L"] = {"pct_6m": gv(r,"涨跌幅")}; time.sleep(0.3)
    r = ask("上证指数 近20日涨跌幅")
    t["M"] = {"sh_20d": gv(r,"涨跌幅")}; time.sleep(0.3)
    r = ask("创业板指 近20日涨跌幅")
    t["M"]["cyb_20d"] = gv(r,"涨跌幅")
    return t

STD = [("C","当季EPS同比","+25%起(40%+更佳),营收≥25%"),
       ("A","年度收益增长","3年EPS复合+25%/ROE≥17%/现金流≥EPS"),
       ("N","新催化/新高","新产品/新景气/创52周新高"),
       ("S","供需","放量/缩量/流通适中/低负债"),
       ("L","领涨强度","RS≥80(近6月百分位近似)"),
       ("I","机构持仓(欧奈尔口径)","前十大中mutual funds+pension+insurance"),
       ("M","大盘方向","确认上升市才买(总开关)")]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--holders-detail", action="store_true")
    args = ap.parse_args()
    for stock in args.tickers.split(","):
        stock = stock.strip()
        if not stock: continue
        # 代码解析: 6位数字直接用, 否则问财解析
        code = stock if stock.isdigit() and len(stock) == 6 else None
        if not code:
            r = ask(stock + "最新价")
            code = str(gv(r, "股票代码") or "").split(".")[0] or stock
        t = fetch_basics(stock)
        h = fetch_top10(code)
        t["I"] = {"oneil_count": h.get("oneil_count"), "oneil_pct": h.get("oneil_pct"),
                  "end_date": h.get("end_date"), "detail": h.get("detail_count"),
                  "detail_pct": h.get("detail_pct")}
        if "error" in h: t["I"]["error"] = h["error"]
        print("\n### " + stock + " CAN SLIM 七要素体检\n")
        print("| 要素 | 欧奈尔标准 | 实际值 |")
        print("|---|---|---|")
        for e, name, std in STD:
            d = t.get(e, {})
            if e == "I":
                oc = d.get("oneil_count","--"); op = d.get("oneil_pct","--")
                det = d.get("detail") or {}
                parts = [f"欧奈尔机构={oc}家/{op}%"]
                if det:
                    parts.append(f"公募{det.get('mutual_fund',0)}/社保{det.get('social_security',0)}/保险{det.get('insurance',0)}")
                    extras = []
                    if det.get("controller"): extras.append(f"控股{det['controller']}(不数)")
                    if det.get("northbound"): extras.append(f"北向{det['northbound']}(不数)")
                    if det.get("private_fund"): extras.append(f"私募{det['private_fund']}(不数)")
                    if extras: parts.append(" ".join(extras))
                actual = "; ".join(str(p) for p in parts)
            else:
                parts = [k+"="+str(v) for k,v in d.items() if v is not None]
                actual = "; ".join(parts) if parts else "数据缺失"
            print("| **" + e + " " + name + "** | " + std + " | " + actual + " |")
        print("\n> 打分由Claude按七要素标准综合判断\n")
        if args.holders_detail and "holders" in h:
            print("#### 十大流通股东逐席(" + h.get("end_date","") + ")\n")
            print("| # | 股东名称 | 占流通比 | 欧奈尔口径 |")
            print("|---:|---|---:|---|")
            for hd in h["holders"]:
                flag = "✅" if hd["cat"] in ("mutual_fund","social_security","insurance") else "❌"
                print("| {} | {} | {:.2f}% | {} {} |".format(hd["rank"], hd["name"][:30], hd["ratio"], flag, hd["label"]))
            print()
        if args.json:
            print(json.dumps(t, ensure_ascii=False, indent=2, default=str))
