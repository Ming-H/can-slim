#!/usr/bin/env python3
"""CAN SLIM v4.0 — 七要素全量, 忠实欧奈尔原书.
C: EPS增速 | A: ROE+现金流 | N: 52周高点 | S: 量比+负债 | L: 行业排名+行业组排名 | I: 十大流通股东欧奈尔口径 | M: 派发日+跟进日
"""
import argparse, json, os, secrets, time, urllib.request

IW = "https://openapi.iwencai.com/v1/query2data"

def ask(q):
    k = os.environ.get("IWENCAI_API_KEY","")
    if not k: return {}
    b = json.dumps({"query":q,"perpage":5,"page":1}).encode()
    r = urllib.request.Request(IW, data=b, headers={
        "Authorization":"Bearer "+k,"Content-Type":"application/json",
        "X-Claw-Call-Type":"normal","X-Claw-Skill-Id":"hithink-finance-query",
        "X-Claw-Skill-Version":"1.0.0","X-Claw-Plugin-Id":"none",
        "X-Claw-Plugin-Version":"none","X-Claw-Trace-Id":secrets.token_hex(32)})
    try:
        d = json.loads(urllib.request.urlopen(r,timeout=30).read().decode("utf-8"))
        ds = d.get("datas") or []
        return ds[0] if ds else {}
    except: return {}

def gv(row, *kws):
    if not row: return None
    for k, v in row.items():
        for kw in kws:
            if kw in str(k):
                try: return round(float(str(v).replace(",","").replace("%","").strip()),2)
                except (TypeError,ValueError): return str(v)[:30]
    return None

# ══ I: 十大流通股东(v3.0) ══
def ch(n, t):
    n, t = str(n), str(t)
    if "社保" in n or "社保" in t: return "social_security","社保(≈pension)"
    if "私募" in n or "私募" in t: return "private_fund","私募(不数)"
    if "证券投资基金" in t or ("基金" in n and any(b in n for b in ["银行","证券","资产管理"])): return "mutual_fund","公募基金"
    if "保险" in t or any(k in n for k in ["保险","人寿","国寿","泰康"]): return "insurance","保险"
    if "香港中央结算" in n: return "northbound","北向汇总(不数)"
    if "个人" in t or "自然人" in t: return "individual","个人"
    if any(k in t for k in ["基金","证券投资"]): return "mutual_fund","公募基金"
    return "other","其他"

def top10(code):
    sym = ("SH" if str(code).startswith("6") else "SZ") + str(code)
    u = "https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/PageAjax?code=" + sym
    try:
        r = urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"})
        d = json.loads(urllib.request.urlopen(r, timeout=15).read().decode("utf-8"))
    except: return {"error":"emweb failed"}
    hs = d.get("sdltgd") or []
    if not hs: return {"error":"no data"}
    ed = (hs[0].get("END_DATE") or "")[:10]
    det, st, pc = [], {}, {}
    for h in hs:
        n, t = h.get("HOLDER_NAME",""), h.get("HOLDER_TYPE","")
        ra = h.get("FREE_HOLDNUM_RATIO",0) or 0
        c, lb = ch(n, t)
        st[c] = st.get(c,0)+1; pc[c] = pc.get(c,0)+ra
        det.append({"rank":h.get("HOLDER_RANK",""),"name":n,"type":t,"ratio":round(ra,2),"cat":c,"label":lb})
    oc = st.get("mutual_fund",0)+st.get("social_security",0)+st.get("insurance",0)
    op = round(pc.get("mutual_fund",0)+pc.get("social_security",0)+pc.get("insurance",0),2)
    return {"end_date":ed,"oneil_count":oc,"oneil_pct":op,"detail_count":st,
            "detail_pct":{k2:round(v2,2) for k2,v2 in pc.items() if v2>0},"holders":det}

# ══ I 多期: 十大流通股东历史趋势(v4.0) ══
def top10_multi(code):
    """拉多期十大流通股东, 输出欧奈尔口径逐期统计."""
    sym = code + (".SH" if str(code).startswith("6") else ".SZ")
    u = ('https://datacenter-web.eastmoney.com/api/data/v1/get?'
         'reportName=RPT_F10_EH_FREEHOLDERS&columns=ALL&'
         f'filter=(SECUCODE%3D%22{sym}%22)'
         '&sortColumns=END_DATE+DESC,HOLDER_RANK+ASC&pageSize=60&source=HSF10&client=PC')
    try:
        r = urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"})
        d = json.loads(urllib.request.urlopen(r, timeout=15).read().decode("utf-8"))
    except: return {"error":"multi-period API failed"}
    rows = (d.get("result") or {}).get("data") or []
    from collections import defaultdict
    by_p = defaultdict(list)
    for row in rows:
        ed = (row.get("END_DATE") or "")[:10]
        nm = row.get("HOLDER_NAME","")
        tp = row.get("HOLDER_TYPE","")
        ra = row.get("FREE_HOLDNUM_RATIO",0) or 0
        cg = row.get("HOLDNUM_CHANGE_NAME","") or row.get("HOLD_CHANGE","")
        if not nm or ra <= 0: continue
        c, lb = ch(nm, tp)
        by_p[ed].append({"name":nm,"type":tp,"ratio":round(ra,2),"cat":c,"label":lb,"chg":cg})
    out = []
    for ed in sorted(by_p.keys(), reverse=True):
        hs = by_p[ed]
        if len(hs) < 5: continue
        cats = defaultdict(lambda: {"n":0,"pct":0.0,"new":0})
        for h in hs:
            cats[h["cat"]]["n"] += 1
            cats[h["cat"]]["pct"] += h["ratio"]
            if h["chg"] in ("新进","增加"): cats[h["cat"]]["new"] += 1
        oc = sum(cats[c]["n"] for c in ["mutual_fund","social_security","insurance"])
        op = round(sum(cats[c]["pct"] for c in ["mutual_fund","social_security","insurance"]),2)
        on = sum(cats[c]["new"] for c in ["mutual_fund","social_security","insurance"])
        out.append({"period":ed,"oneil_count":oc,"oneil_pct":op,"oneil_new_or_up":on,
                   "detail":{c:cats[c]["n"] for c in ["mutual_fund","social_security","insurance","northbound","private_fund","other"] if cats[c]["n"]>0},
                   "holders":hs})
    return {"periods":out}

# ══ M: 派发日+跟进日(东财K线) ══
def market_dir():
    u = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?"
         "secid=1.000001&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56,f57"
         "&klt=101&fqt=1&lmt=30&end=20500101")
    try:
        r = urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"})
        d = json.loads(urllib.request.urlopen(r, timeout=15).read().decode("utf-8"))
        kl = (d.get("data") or {}).get("klines") or []
    except: return {"error":"kline failed"}
    bars = [{"d":k.split(",")[0],"c":float(k.split(",")[2]),"v":float(k.split(",")[5])} for k in kl]
    # 派发日
    dist = []
    for i in range(1,len(bars)):
        if bars[i]["c"] < bars[i-1]["c"] and bars[i]["v"] > bars[i-1]["v"]:
            ch2 = (bars[i]["c"]/bars[i-1]["c"]-1)*100
            dist.append({"date":bars[i]["d"],"chg":round(ch2,2)})
    recent_dist = [d2 for d2 in dist if d2["date"] >= bars[-25]["d"] if len(bars)>=25] if len(bars)>=25 else dist
    # 跟进日
    ftd = None
    for i in range(len(bars)-1, 3, -1):
        chg = (bars[i]["c"]/bars[i-1]["c"]-1)*100
        if chg >= 1.5 and bars[i]["v"] > bars[i-1]["v"]:
            for back in range(4, 8):
                if i-back >= 0:
                    base = min(bars[j]["c"] for j in range(max(0,i-back), i))
                    if bars[i-back]["c"] <= base:
                        ftd = {"date":bars[i]["d"],"chg":round(chg,2),"day":back}
                        break
            if ftd: break
    verdict = "上升确认" if ftd else ("见顶警戒" if len(recent_dist)>=5 else "中性/观望")
    return {"sh_close":bars[-1]["c"],"sh_date":bars[-1]["d"],
            "dist_day_count":len(recent_dist),"dist_days":recent_dist[-5:],
            "follow_through":ftd,"verdict":verdict}

# ══ 六要素(问财) ══
def basics(stock):
    t = {}
    # C
    r = ask(stock+"最近一季每股收益同比增长率 最近一季营业收入同比增长率")
    t["C"] = {"eps_yoy":gv(r,"每股收益同比增长"),"rev_yoy":gv(r,"营业收入同比增长")}
    time.sleep(0.3)
    r = ask(stock+"最近一季归母净利润同比增长率")
    t["C"]["np_yoy"] = gv(r,"归母净利润同比增长"); time.sleep(0.3)
    # A (v4.0: 修复现金流查询)
    r = ask(stock+"近三年净利润复合增长率 ROE")
    t["A"] = {"np_3y_cagr":gv(r,"复合增长率"),"roe":gv(r,"ROE","净资产收益率")}; time.sleep(0.3)
    r = ask(stock+"每股经营活动产生的现金流量净额 基本每股收益")
    t["A"]["ocf_per_share"] = gv(r,"每股经营活动","每股经营现金流量")
    t["A"]["eps"] = gv(r,"基本每股收益")
    if t["A"]["ocf_per_share"] and t["A"]["eps"]:
        t["A"]["ocf_eps_ratio"] = round(t["A"]["ocf_per_share"]/t["A"]["eps"],2)
    time.sleep(0.3)
    # N (v4.0: 修复最新价)
    r = ask(stock+"52周最高价 最新收盘价")
    hi = gv(r,"最高价"); px = gv(r,"收盘价","最新价")
    t["N"] = {"hi_52w":hi,"price":px,
              "from_high_pct":round((px/hi-1)*100,1) if hi and px and hi>0 else None}; time.sleep(0.3)
    # S
    r = ask(stock+"量比 换手率 流通市值")
    t["S"] = {"volume_ratio":gv(r,"量比"),"turnover":gv(r,"换手率"),"float_mcap_yi":round(gv(r,"流通市值")/1e8,0) if gv(r,"流通市值") else None}; time.sleep(0.3)
    r = ask(stock+"资产负债率")
    t["S"]["debt_ratio"] = gv(r,"资产负债率"); time.sleep(0.3)
    # L (v4.0: 行业排名+行业组排名)
    r = ask(stock+"所属行业 板块内近6个月涨幅排名")
    t["L"] = {"industry":gv(r,"二级行业","同花顺行业"),
              "rank_in_industry":gv(r,"行业排名"),
              "pct_6m":gv(r,"涨跌幅[")}; time.sleep(0.3)
    ind = t["L"].get("industry")
    if ind:
        r = ask(str(ind)+"行业 近6个月涨跌幅 行业排名")
        t["L"]["ind_group_chg"] = gv(r,"涨跌幅[")
        t["L"]["ind_group_rank"] = gv(r,"排名")
    return t

STD = [("C","当季EPS同比","+25%起(40%+更佳),营收≥25%"),
       ("A","年度收益增长","3年EPS复合+25%/ROE≥17%/OCF≥EPS"),
       ("N","新催化/新高","新产品/新景气/创52周新高"),
       ("S","供需","放量/缩量/流通适中/低负债"),
       ("L","领涨强度","行业前1-2名+行业组强势"),
       ("I","机构持仓(欧奈尔)","mutual funds+pension+insurance"),
       ("M","大盘方向(总开关)","跟进日确认/派发日<5")]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--holders-detail", action="store_true")
    args = ap.parse_args()
    for stock in args.tickers.split(","):
        stock = stock.strip()
        if not stock: continue
        code = stock if stock.isdigit() and len(stock)==6 else None
        if not code:
            r = ask(stock+"最新价")
            code = str(gv(r,"股票代码") or "").split(".")[0] or stock
        t = basics(stock)
        h = top10(code)
        t["I"] = {"oneil_count":h.get("oneil_count"),"oneil_pct":h.get("oneil_pct"),
                  "end_date":h.get("end_date"),"detail":h.get("detail_count")}
        if "error" in h: t["I"]["error"] = h["error"]
        m = market_dir()
        t["M"] = {"sh_close":m.get("sh_close"),"dist_days":m.get("dist_day_count"),
                  "follow_through":m.get("follow_through"),"verdict":m.get("verdict")}
        print("\n### "+stock+" CAN SLIM 七要素体检\n")
        print("| 要素 | 欧奈尔标准 | 实际值 |")
        print("|---|---|---|")
        for e, name, std in STD:
            d = t.get(e, {})
            parts = [k+"="+str(v) for k,v in d.items() if v is not None]
            actual = "; ".join(parts) if parts else "数据缺失"
            print("| **"+e+" "+name+"** | "+std+" | "+actual+" |")
        print("\n> 打分由Claude按七要素标准综合判断\n")
        if args.holders_detail and "holders" in h:
            print("#### 十大流通股东逐席("+h.get("end_date","")+")\n")
            print("| # | 股东名称 | 占流通比 | 欧奈尔口径 |")
            print("|---:|---|---:|---|")
            for hd in h["holders"]:
                fl = "✅" if hd["cat"] in ("mutual_fund","social_security","insurance") else "❌"
                print("| "+str(hd["rank"])+" | "+hd["name"][:30]+" | "+str(hd["ratio"])+"% | "+fl+" "+hd["label"]+" |")
            print()
        # I 多期趋势
        multi = top10_multi(code)
        if "periods" in multi and multi["periods"]:
            print("#### I 要素·十大流通股东多期趋势(欧奈尔口径)\n")
            print("| 报告期 | 欧奈尔机构 | 占流通比 | 新进/增持 | 公募 | 社保 | 保险 | 北向(不数) |")
            print("|---|---:|---:|---:|---:|---:|---:|---:|")
            for p in multi["periods"]:
                dt = p.get("detail",{})
                print(f"| {p['period']} | **{p['oneil_count']}家** | {p['oneil_pct']}% | {p['oneil_new_or_up']} | {dt.get('mutual_fund',0)} | {dt.get('social_security',0)} | {dt.get('insurance',0)} | {dt.get('northbound',0)} |")
            # 趋势判定
            if len(multi["periods"]) >= 2:
                latest, prev = multi["periods"][0], multi["periods"][1]
                if latest["oneil_count"] > prev["oneil_count"]:
                    trend = "📈 机构家数在增加(欧奈尔正面信号)"
                elif latest["oneil_count"] < prev["oneil_count"]:
                    trend = "📉 机构家数在减少(警惕)"
                else:
                    trend = "→ 持平"
                print(f"\n**趋势**: {trend}\n")
        if args.json:
            print(json.dumps(t, ensure_ascii=False, indent=2, default=str))
