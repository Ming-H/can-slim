# can-slim · 笑傲股市 CAN SLIM 选股 Skill

> 把威廉·欧奈尔《笑傲股市》的 **CAN SLIM** 选股法则，抽象成可执行的 Claude Code skill。
> 配合同花顺问财接口取数，按 **C / A / N / S / L / I / M** 七要素做选股体检。

⚠️ **声明**：本技能提供选股**框架与体检清单**，**非投资建议，不荐股、不给买卖点承诺**。CAN SLIM 原版阈值源自美股，A 股应用需自行校准。市场有风险。

---

## 这是什么

一个**混合型** skill：
- **知识层**：CAN SLIM 七要素方法论（当季收益 / 年度收益 / 新催化新高 / 供需 / 领涨强度 / 机构持仓 / 大盘方向）。
- **执行层**：分步选股工作流 + 轻量辅助脚本，调用问财接口批量取数、汇总成体检表。

## 依赖

1. 同花顺问财三个 skill（数据源）：
   - `hithink-finance-query`（C / A / I）
   - `hithink-market-query`（N / S / L）
   - `hithink-zhishu-query`（M）
2. 环境变量 **`IWENCAI_API_KEY`**：从 https://www.iwencai.com/skillhub 获取。

## 安装

### 方式 A：符号链接（开发友好，改了即生效）
```bash
ln -s /path/to/my-skills/can-slim ~/.claude/skills/can-slim
```

### 方式 B：复制
```bash
rsync -a --exclude='.git' --exclude='.DS_Store' \
  /path/to/my-skills/can-slim/ ~/.claude/skills/can-slim/
```

安装后**新开一个 Claude Code 会话**，输入"用 CAN SLIM 帮我选股"或 `/can-slim` 即可触发。

## 辅助脚本

```bash
# 初筛候选
python3 scripts/canslim_screener.py --screen "最近一季净利润同比增长大于25%且股价创52周新高的股票"

# 对指定股票做七要素体检
python3 scripts/canslim_screener.py --tickers "宁德时代,比亚迪"
```

脚本只取数汇总，**不打分**——最终判断由 Claude 按 `SKILL.md` 七要素表综合做出。

## 文件结构

```
can-slim/
├── SKILL.md                         # 主入口：方法论 + 选股工作流 + 问财对接
├── scripts/canslim_screener.py      # 轻量取数汇总脚本
├── references/
│   ├── canslim-deep-dive.md         # 七要素详细标准与执行纪律（严格对照原书）
│   ├── iwencai-query-templates.md   # 问财 query 模板库（含实测可用问法与避坑）
│   └── case-study-20261005-songfa.md # 实测案例：新判据在真实标的上的判定范例
├── README.md
└── LICENSE
```

## 参考

- 威廉·欧奈尔《笑傲股市》（*How to Make Money in Stocks*）
- IBD（Investor's Business Daily）CAN SLIM 体系

## License

MIT


---

## invest 技能家族

本技能是个人投资研究技能族 **invest** 的成员（本地 monorepo 开发、按单品仓发布，全族数据流：发现→跟踪→决策）。

| 仓库 | 角色 | 说明 |
|---|---|---|
| [earnings-reader](https://github.com/Ming-H/earnings-reader) | 季频任务·财报筛选 | 财报披露期对指定日期跑确定性流程：40%三线闸门→近4季三线明细→飞书监测日报+台账，无模型判定 |
| [a-share-review](https://github.com/Ming-H/a-share-review) | 日频哨兵·盯盘复盘 | 大盘三板块复盘/关注标的全息卡/公告雷达解读+昨日观察回检，产飞书复盘文档 |
| [tenscreener](https://github.com/Ming-H/tenscreener) | 判定引擎·十倍股分级 | 单标的五问漏斗判定（时代β/行业β/个股α/发现度/风险）+ watch/track 跟踪，Stage1 三线40%硬闸 |
| [jingshui](https://github.com/Ming-H/jingshui) | 方法论·总典 | 静水2008 投资体系：选股方法论/六段式财报分析/选股执行SOP |
| [本仓](https://github.com/Ming-H/can-slim) | 方法论·体检典 | 欧奈尔《笑傲股市》CAN SLIM 七要素清单 |
| [lynch](https://github.com/Ming-H/lynch) | 方法论·透镜典 | 彼得·林奇六分类/估值尺/避雷清单 |
| [cninfo-disclosure](https://github.com/Ming-H/cninfo-disclosure) | 数据底座 | 巨潮财报/招股书 + 港交所 + 东财券商研报 PDF 供给 |

**安装**（Claude Code 只认平铺一层 `skills/<名>/SKILL.md`）：

```bash
# 用户级
git clone https://github.com/Ming-H/can-slim.git ~/.claude/skills/can-slim/
# 或项目级
git clone https://github.com/Ming-H/can-slim.git <你的项目>/.claude/skills/can-slim/
```

> 仅供学习研究，不构成投资建议。
