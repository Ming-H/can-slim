#!/usr/bin/env python3
"""CAN SLIM 七要素取数 — 默认走同花顺 iFinD MCP（custom.ifind 连接器），
--source iwencai 时回退问财直连（需有效 IWENCAI_API_KEY 或 custom.iwencai）。

只取数不打分；串行调用，间隔 0.6s（免费版并发上限每秒 2 个）。
"""
import argparse, json, os, secrets, sys, time, urllib.error, urllib.request

sys.path.insert(0, os.path.expanduser("~/workspace/custom-connectors/custom.ifind/bin"))

# ---------------- iFinD 后端 ----------------

def _extract_text(data):
    """从 MCP tools/call 返回里抽出文本内容，表格转成紧凑行。"""
    try:
        contents = data["result"]["content"]
    except (TypeError, KeyError):
        return str(data)[:600]
    parts = []
    for c in contents:
        text = c.get("text", "") if isinstance(c, dict) else str(c)
        try:
            parsed = json.loads(text)
            data = parsed.get("data", {}) if isinstance(parsed, dict) else {}
            if isinstance(data, dict) and data.get("answer"):
                lines = str(data["answer"]).splitlines()
                parts.append("\n".join(lines[:14]))
                continue
            tables = data.get("tables") if isinstance(data, dict) else None
            if tables:
                for tbl in tables:
                    if isinstance(tbl, list):
                        for row in tbl:
                            if isinstance(row, list):
                                parts.append(" | ".join(str(x) for x in row))
                            else:
                                parts.append(str(row))
                    else:
                        parts.append(str(tbl)[:400])
                continue
        except (json.JSONDecodeError, AttributeError):
            pass
        parts.append(text[:800])
    return "\n".join(parts) if parts else "（空返回）"

class _DirectIfindMcp:
    """无连接器环境时的直连实现：密钥读环境变量 IFIND_MCP_KEY，
    从 https://mcp.51ifind.com 个人中心密钥管理获取。"""
    BASE = "https://api-mcp.51ifind.com:8643/ds-mcp-servers"
    SERVERS = {
        "stock": f"{BASE}/hexin-ifind-ds-stock-mcp",
        "index": f"{BASE}/hexin-ifind-ds-index-mcp",
    }

    def __init__(self, server):
        self.url = self.SERVERS[server]
        self.key = os.environ.get("IFIND_MCP_KEY", "")
        if not self.key:
            raise SystemExit("未设置 IFIND_MCP_KEY，且无 custom.ifind 连接器")
        self.session = None
        self.req_id = 0

    def _post(self, payload, timeout=60):
        headers = {"Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream",
                   "Authorization": self.key, "User-Agent": "can-slim"}
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(self.url, data=json.dumps(payload).encode(),
                                     headers=headers)
        opener = urllib.request.build_opener(_NoRedirect())
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            session = resp.headers.get("Mcp-Session-Id")
            status = resp.status
        data = None
        if raw.strip():
            lines = [ln[5:].strip() for ln in raw.splitlines() if ln.startswith("data:")]
            try:
                data = json.loads(lines[-1] if lines else raw)
            except json.JSONDecodeError:
                data = raw
        return status, session, data

    def call(self, tool, params):
        if not self.session:
            self.req_id += 1
            status, session, _ = self._post({
                "jsonrpc": "2.0", "id": self.req_id, "method": "initialize",
                "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                           "clientInfo": {"name": "http-client", "version": "1.0.0"}}},
                timeout=30)
            if status >= 400 or not session:
                raise SystemExit(f"iFinD initialize failed: HTTP {status}")
            self.session = session
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, timeout=10)
        self.req_id += 1
        return self._post({"jsonrpc": "2.0", "id": self.req_id, "method": "tools/call",
                           "params": {"name": tool, "arguments": params}})[::2]

class IfindBackend:
    def __init__(self):
        try:
            from ifind_mcp import IfindMcp
            self._cls = IfindMcp
        except ImportError:
            self._cls = _DirectIfindMcp
        self._clients = {}

    def call(self, server, tool, params):
        if server not in self._clients:
            self._clients[server] = self._cls(server)
        try:
            _, data = self._clients[server].call(tool, params)
            return _extract_text(data)
        except SystemExit as exc:
            return f"取数失败: {exc}"
        except Exception as exc:
            return f"取数失败: {exc}"
        finally:
            time.sleep(0.6)

def fetch_ifind(stock, be, market_cache):
    t = {}
    t["C"] = be.call("stock", "get_stock_financials",
        {"query": f"{stock}最近一季每股收益同比增长率、营业收入同比增长率、归母净利润同比增长率"})
    t["A"] = be.call("stock", "get_stock_financials",
        {"query": f"{stock}近三年净利润复合增长率、净资产收益率ROE、每股经营现金流量、基本每股收益、资产负债率"})
    t["N"] = be.call("stock", "get_stock_performance",
        {"query": f"{stock}最新价、52周最高价、近1年涨跌幅"})
    t["S"] = be.call("stock", "stock_highfreq_quotes",
        {"symbols": stock, "indicators": "最新价,量比,换手率,流通市值,总市值",
         "data_mode": "real_time", "interval": 1})
    t["L"] = be.call("stock", "get_stock_performance",
        {"query": f"{stock}近3个月涨跌幅、近6个月涨跌幅、近1年涨跌幅"})
    t["I"] = be.call("stock", "get_stock_shareholders",
        {"query": f"{stock}机构投资者持股比例、基金持股比例、机构持股家数"})
    if "M" not in market_cache:
        market_cache["M"] = be.call("index", "index_data",
            {"query": "上证指数、沪深300、创业板指近20个交易日涨跌幅"})
    t["M"] = market_cache["M"]
    return t

# ---------------- 问财后端（回退） ----------------

IW_URL = "https://openapi.iwencai.com/v1/query2data"

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError("redirect refused, verify the endpoint")

def ask_iwencai(query, limit=5):
    body = json.dumps({"query": query, "perpage": limit, "page": 1}).encode()
    req = urllib.request.Request(IW_URL, data=body, headers={
        "Content-Type": "application/json",
        "X-Claw-Call-Type": "normal",
        "X-Claw-Skill-Id": "hithink-finance-query",
        "X-Claw-Skill-Version": "1.0.0",
        "X-Claw-Plugin-Id": "none",
        "X-Claw-Plugin-Version": "none",
        "X-Claw-Trace-Id": secrets.token_hex(32)})
    try:
        sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
        from dynamic_credentials import add_surrogate_to_request
        add_surrogate_to_request(req, "custom.iwencai",
                                 allowed_hosts=["openapi.iwencai.com"])
    except Exception:
        key = os.environ.get("IWENCAI_API_KEY", "")
        if not key:
            print("问财取数失败：无 custom.iwencai 连接器凭据，也未设置 "
                  "IWENCAI_API_KEY", file=sys.stderr)
            return {}
        req.add_header("Authorization", "Bearer " + key)
    try:
        opener = urllib.request.build_opener(_NoRedirect())
        with opener.open(req, timeout=30) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        datas = d.get("datas") or []
        return datas[0] if datas else {}
    except Exception as exc:
        print(f"问财取数失败: {exc}", file=sys.stderr)
        return {}

def fetch_iwencai(stock):
    queries = {
        "C": stock + "最近一季每股收益同比增长率 最近一季营业收入同比增长率 最近一季归母净利润同比增长率",
        "A": stock + "近三年净利润复合增长率 ROE 每股经营现金流量 基本每股收益 资产负债率",
        "N": stock + "52周最高价 最新价 近1年涨跌幅",
        "S": stock + "量比 换手率 流通市值",
        "L": stock + "近6个月涨跌幅",
        "I": stock + "主力资金近5日净流入 机构持股比例",
        "M": "上证指数 创业板指 近20日涨跌幅",
    }
    t = {}
    for k, q in queries.items():
        row = ask_iwencai(q)
        t[k] = "; ".join(f"{a}={b}" for a, b in row.items()) if row else "数据缺失"
        time.sleep(0.3)
    return t

# ---------------- 输出 ----------------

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
    ap.add_argument("--source", choices=["ifind", "iwencai"], default="ifind")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    be = IfindBackend() if args.source == "ifind" else None
    market_cache = {}
    for stock in args.tickers.split(","):
        stock = stock.strip()
        if not stock:
            continue
        t = fetch_ifind(stock, be, market_cache) if be else fetch_iwencai(stock)
        print(f"\n### {stock} CAN SLIM 七要素体检（数据源: {args.source}）\n")
        for e, name, std in STANDARDS:
            print(f"**{e} {name}**（标准: {std}）")
            print(t.get(e, "数据缺失"))
            print()
        print("> 打分由助手按七要素标准综合判断\n")
        if args.json:
            print(json.dumps(t, ensure_ascii=False, indent=2))
