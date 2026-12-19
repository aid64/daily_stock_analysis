# -*- coding: utf-8 -*-
"""事件套利监控服务：扫描全市场公告中的要约收购/现金选择权/私有化/主动退市事件。

背景（2026-08 广域调研定稿，详见 quant_research/HANDOFF.md 第 4 节）：
此类事件 2025 年 A 股发生 9 起，实盘参与者单笔收益 2.5%-18%（玉龙股份/
中航产融/ST新潮/德邦等）。价差由要约价/现金选择权价格合约锁定，属于
"确定性价差"而非预测性策略，因此不需要回测验证，适合小资金（容量小、
机构无法参与）。

数据源（2026-08-18 实测验证）：
- ak.stock_notice_report(symbol="全部", date=YYYYMMDD)：东财全市场日公告流
  （约 500-1300 条/日，含 代码/名称/公告标题/公告类型/公告日期/网址），
  关键词过滤实测在 2026-08-12 命中 ST龙元(600491) 要约收购 3 条公告。

使用方式：作为 schedule 模式后台任务周期调用 run_once()（见 main.py 注册）。
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# 事件关键词：标题命中即视为疑似事件
EVENT_KEYWORDS: tuple[str, ...] = (
    "要约收购",
    "现金选择权",
    "私有化",
    "主动退市",
    "终止上市",
    "吸收合并",  # 私有化/合并退市的标准公告措辞（如南航、ST平能案例）
)
# 噪声排除：命中关键词但含这些模式的标题为风险提示类噪声（如 *ST 股
# "可能因股价低于 1 元而终止上市的风险提示"），不是套利事件。
# "配售"：抢权配售（正股优先配售转债/增发）属另一类事件，且存在正股
# 下跌风险（社区教训：龙建股份抢权正股 -9%），不归入套利信号（P2-1）。
NOISE_PATTERNS: tuple[str, ...] = (
    "风险提示",
    "终止上市风险",
    "终止上市事先告知书",
    "强制退市",
    "终止上市暨摘牌",
    "吸收合并全资子公司",  # 母公司内部重组（无套利意义），区别于换股吸收合并
    "配售",
    # 已期满 / 已清算 / 交割完毕 / 转债兑付类历史收尾公告，不再具有可参与套利窗口
    "要约收购期满",
    "要约期满",
    "要约收购结果",
    "要约结果",
    "清算公告",
    "清算与交割",
    "交割结果",
    "交割完成",
    "实施结果",
    "实施完毕",
    "申报结果",
    "申报还本付息",
)


def is_noise_announcement_title(title: str) -> bool:
    """判断公告标题是否属于风险提示、已期满清算、已撤回或母公司内部吸收合并等非套利噪声。"""
    text = str(title or "")
    if any(pattern in text for pattern in NOISE_PATTERNS):
        return True
    if re.search(r"吸收合并.{0,40}全资子公司", text):
        return True
    if re.search(r"撤回.{0,20}吸收合并", text):
        return True
    return False

# 状态文件保留天数（超过该天数的 seen 记录会被清理）
STATE_RETENTION_DAYS = 7
# 结构化最近事件列表保留天数与最大条数（供 v6.0 验证实验室 / 飞书雷达只读消费）
RECENT_EVENTS_RETENTION_DAYS = 14
MAX_RECENT_EVENTS = 20

# 主板股票代码前缀（不含科创板 688/689、创业板 300/301、北交所 43/83/87/92）
MAIN_BOARD_PREFIXES: tuple[str, ...] = (
    "600", "601", "603", "605", "000", "001", "002", "003",
)


def is_main_board_stock(code: str) -> bool:
    """判断 6 位 A 股代码是否属于沪深主板（用于无双创/北交所权限账户标注）。"""
    base = str(code or "").strip().split(".")[0]
    return len(base) == 6 and base.isdigit() and base.startswith(MAIN_BOARD_PREFIXES)

# 巴菲特套利四问（1988 致股东信），推送时附带提醒用户自查
BUFFETT_FOUR_QUESTIONS = (
    "1. 事件完成的确定性有多大？（收购方实力 / 审批进度 / 股东大会通过概率）",
    "2. 资金会被占用多久？（申报期 + 资金到账，通常 1-3 个月）",
    "3. 有无更优结果可能？（竞价收购 / 换股价值高于现金选择权）",
    "4. 若事件失败，后果如何？（预估跌幅 vs 当前价差，风险收益比）",
)

RISK_NOTES = (
    "⚠️ 风险提示：仅全面要约可 100% 按要约价卖出；部分要约有配售比例风险；"
    "议案被否可能下跌 20%+。单事件仓位建议 ≤ 总资金 10%，请阅读公告原文后再决策。"
)

# 事件驱动检查清单（P2-1，来自 2026-08 社区实盘教训：大智慧换股合并
# 中止审核/立案、广汇部分要约 75% 比例、龙建股份抢权正股 -9% 等）
EVENT_CHECKLIST = (
    "🔎 事件检查清单：",
    "1. 前置生效条件是否明确？（审批/反垄断/股东大会，任一未过即失败）",
    "2. 是否存在审核中止/立案调查风险？（时间成本会吞掉年化收益）",
    "3. 部分要约：锁定收益 = 要约比例 × 要约价，剩余仓位暴露市场波动",
    "4. 时间成本：申报期 + 资金到账通常 1-3 个月，价差需按年化折算",
)

# 格雷厄姆套利年化公式（P2-1）：C=成功概率，G=成功收益，L=失败损失，
# Y=占用年数，P=现价。推送模板提供公式骨架，参数由用户按公告自查填入。
GRAHAM_FORMULA = (
    "📐 格雷厄姆年化收益 = [C×G − (1−C)×L] / (Y×P)"
    "（C=成功概率，G=成功收益，L=失败损失，Y=占用年数，P=现价）"
)


def extract_offer_price(title: str) -> Optional[float]:
    """从公告标题提取要约价格（元/股，best-effort）。

    匹配 "X元/股" 与 "要约价格为X元" 两类措辞；提取失败返回 None
    （推送降级为无价差信息，不影响原有行为）。
    """
    if not title:
        return None

    for pattern in (
        r"(\d+(?:\.\d+)?)\s*元/股",
        r"(?:要约|收购|行权|现金选择权)价格[为约]?\s*(?:人民币)?\s*(\d+(?:\.\d+)?)\s*元(?![\s/]*张|万|亿)",
        r"价格[为]\s*(?:人民币)?\s*(\d+(?:\.\d+)?)\s*元(?![\s/]*张|万|亿)",
    ):
        match = re.search(pattern, title)
        if match:
            try:
                value = float(match.group(1))
            except ValueError:
                continue
            if math.isfinite(value) and 0 < value < 5000.0:
                return value
    return None


def extract_eastmoney_art_code(url: str) -> Optional[str]:
    """从东财公告详情 URL 提取 art_code（如 AN202612081832482962）。"""
    if not url:
        return None
    match = re.search(r"(AN\d{10,})", str(url))
    return match.group(1) if match else None


_BODY_OFFER_PATTERNS: tuple[str, ...] = (
    r"(?:要约收购|全面要约|部分要约|要约|收购)(?:的)?价格(?:调整)?(?:确定)?[为约]?\s*(?:人民币)?\s*(\d+(?:\.\d+)?)\s*元/股",
    r"(?:异议股东)?现金选择权(?:的)?(?:行权)?价格(?:调整)?(?:确定)?[为约]?\s*(?:人民币)?\s*(\d+(?:\.\d+)?)\s*元/股",
    r"(?:要约收购|全面要约|部分要约|现金选择权|收购)价格(?:调整)?(?:确定)?[为约]?\s*(?:人民币)?\s*(\d+(?:\.\d+)?)\s*元(?![\s/]*张|万|亿)",
)


def extract_offer_price_from_body(body: Optional[str]) -> Optional[float]:
    """从东财公告正文提取每股要约/现金选择权价格（严格排除收盘价、保证金与转债 元/张 面值）。"""
    if not body:
        return None
    # 东财 PDF 转文本常在句中换行，先折叠换行再做精准短语匹配
    compact = re.sub(r"[\r\n]+", "", str(body))[:8000]
    for pattern in _BODY_OFFER_PATTERNS:
        match = re.search(pattern, compact)
        if match:
            try:
                value = float(match.group(1))
            except ValueError:
                continue
            if math.isfinite(value) and 0 < value < 5000.0:
                return value
    return None


def _to_tencent_stock_code(code: str) -> Optional[str]:
    base = str(code or "").strip().upper().split(".")[0]
    if base.startswith(("SH", "SZ")) and len(base) == 8 and base[2:].isdigit():
        return base[:2].lower() + base[2:]
    if len(base) != 6 or not base.isdigit():
        return None
    if base.startswith(("6", "5")):
        return f"sh{base}"
    if base.startswith(("0", "3", "1")):
        return f"sz{base}"
    return None


def _parse_tencent_stock_price(raw: str) -> Optional[float]:
    for line in str(raw or "").strip().splitlines():
        if "~" not in line:
            continue
        parts = line.split("~")
        if len(parts) < 5:
            continue
        try:
            value = float(parts[3])
        except (TypeError, ValueError):
            continue
        if math.isfinite(value) and value > 0:
            return value
    return None


def classify_signal(
    offer_price: Optional[float], current_price: Optional[float]
) -> tuple[str, Optional[float]]:
    """按要约价 vs 现价分类信号（P2-1 假套利排除）。

    Returns:
        (signal_class, spread_pct)：
        - ("arbitrage", +X)：要约价 ≥ 现价，存在锁定价差（%）
        - ("speculative", -X)：要约价 < 现价，市价已高于要约价
          （亚振家居/艾艾精工型纯投机盘，无套利意义）
        - ("unknown", None)：要约价或现价缺失（无法判定，不降级）
    """
    if offer_price is None or current_price is None or current_price <= 0:
        return ("unknown", None)
    spread_pct = (offer_price / current_price - 1.0) * 100.0
    if offer_price >= current_price:
        return ("arbitrage", spread_pct)
    return ("speculative", spread_pct)


class _EventItem:
    """单条疑似事件公告（内部结构）。"""

    __slots__ = (
        "code", "name", "title", "notice_type", "notice_date", "url", "keyword",
        "offer_price", "current_price", "signal_class", "spread_pct",
    )

    def __init__(
        self,
        code: str,
        name: str,
        title: str,
        notice_type: str,
        notice_date: str,
        url: str,
        keyword: str,
    ) -> None:
        self.code = code
        self.name = name
        self.title = title
        self.notice_type = notice_type
        self.notice_date = notice_date
        self.url = url
        self.keyword = keyword
        # P2-1 富化字段（run_once 中填充；None = 不可得，推送降级）
        self.offer_price: Optional[float] = None
        self.current_price: Optional[float] = None
        self.signal_class: Optional[str] = None
        self.spread_pct: Optional[float] = None

    @property
    def fingerprint(self) -> str:
        """去重指纹：URL 哈希（同一条公告跨日重复推送时 URL 稳定）。"""
        digest = hashlib.md5(self.url.encode("utf-8"), usedforsecurity=False).hexdigest()
        return f"{self.code}:{digest}"

    def to_record(self) -> Dict[str, Any]:
        """序列化为结构化事件字典，供 v6.0 卫星 A 雷达持久化展示。"""
        spread: Optional[float] = None
        if self.spread_pct is not None and math.isfinite(self.spread_pct):
            spread = round(float(self.spread_pct), 2)
        return {
            "fingerprint": self.fingerprint,
            "code": self.code,
            "name": self.name,
            "title": self.title,
            "notice_type": self.notice_type,
            "notice_date": str(self.notice_date or "").replace("-", "")[:8],
            "url": self.url,
            "keyword": self.keyword,
            "offer_price": self.offer_price,
            "current_price": self.current_price,
            "signal_class": self.signal_class or "unknown",
            "spread_pct": spread,
            "main_board_eligible": is_main_board_stock(self.code),
        }


class EventArbitrageMonitorService:
    """事件套利监控：公告扫描 → 关键词过滤 → 去重 → 推送。"""

    def __init__(
        self,
        *,
        notifier: Optional[Any] = None,
        state_path: Optional[Path] = None,
        now_provider: Optional[Callable[[], date]] = None,
        lookback_days: int = 1,
        price_fetcher: Optional[Callable[[str], Optional[float]]] = None,
        notice_body_fetcher: Optional[Callable[[str], Optional[str]]] = None,
    ) -> None:
        """初始化。

        Args:
            notifier: 通知服务（缺省时在首次推送前懒加载 NotificationService）
            state_path: 去重状态文件路径（默认 data/cache/event_arbitrage_state.json）
            now_provider: 当前日期提供器（测试注入用）
            lookback_days: 向前扫描天数（默认 1 = 今天 + 昨天，重启不漏）
            price_fetcher: 现价获取器（P2-1，参数为股票代码，返回最新价或
                None；缺省优先腾讯实时行情、回落 akshare 单券询价，失败降级为 None）
            notice_body_fetcher: 公告正文获取器（参数为公告详情 URL，返回正文文本或 None；
                仅在标题未含价格时按需调用，失败 fail-open 返回 None）
        """
        self.notifier = notifier
        self.now_provider = now_provider or date.today
        self.lookback_days = max(0, int(lookback_days))
        self.price_fetcher = price_fetcher or self._default_price_fetcher
        self.notice_body_fetcher = notice_body_fetcher or self._default_notice_body_fetcher
        project_root = Path(__file__).resolve().parents[2]
        self.state_path = Path(state_path) if state_path else (
            project_root / "data" / "cache" / "event_arbitrage_state.json"
        )
        self._seen: Optional[Dict[str, str]] = None  # fingerprint -> notice_date
        self._recent_events: List[Dict[str, Any]] = []
        self._last_scan_at: Optional[str] = None
        # 2026-11-27 加：已扫完的公告日期 -> 抓到的原始 records。
        #
        # _fetch_announcements() 每次调用 ak.stock_notice_report() 拉全市场公告，
        # 实测单次 87-93 秒。scan_dates 默认是 [今天-1, 今天]，于是每轮都付
        # 两份全量成本（实测 187 秒），而「昨天」的公告在当天结束前就已固定。
        # 这里只缓存「已经过去的日子」：今天的公告仍在滚动更新，每轮必重拉。
        # 进程内缓存，跨重启不保留——重启后补一次历史可接受。
        self._closed_day_cache: Dict[str, List[Dict[str, Any]]] = {}


    @staticmethod
    def _default_notice_body_fetcher(url: str) -> Optional[str]:
        """按东财公告 art_code 拉取第 1 页正文（best-effort，8s 超时，失败返回 None）。"""
        art_code = extract_eastmoney_art_code(url)
        if not art_code:
            return None
        api_url = (
            f"https://np-cnotice-stock.eastmoney.com/api/content/ann"
            f"?art_code={art_code}&client_source=web&page_index=1"
        )
        try:
            req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
            content = (payload.get("data") or {}).get("notice_content")
            return str(content)[:8000] if content else None
        except Exception as exc:  # noqa: BLE001 - 正文拉取失败降级为无价差，不阻断监控
            logger.debug("[EventArbitrageMonitor] %s 正文获取失败: %s", art_code, exc)
            return None

    @staticmethod
    def _default_price_fetcher(code: str) -> Optional[float]:
        """优先腾讯实时行情（qt.gtimg.cn），回落 akshare 单券询价；任何失败返回 None。"""
        tc_code = _to_tencent_stock_code(code)
        if tc_code:
            try:
                req = urllib.request.Request(
                    f"https://qt.gtimg.cn/q={tc_code}",
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                with urllib.request.urlopen(req, timeout=6.0) as resp:
                    raw = resp.read().decode("gbk", errors="ignore")
                px = _parse_tencent_stock_price(raw)
                if px is not None:
                    return px
            except Exception as exc:  # noqa: BLE001
                logger.debug("[EventArbitrageMonitor] %s 腾讯现价获取失败，回落 akshare: %s", code, exc)
        try:
            import akshare as ak

            df = ak.stock_bid_ask_em(symbol=code)
            if df is None or len(df) == 0:
                return None
            pair = df[df["item"] == "最新"]
            if len(pair) == 0:
                return None
            value = float(pair["value"].iloc[0])
            # 2026-11-30 修：inf 通过 value > 0 后被当成现价返回，
            # 随后进入溢价/套利计算。
            return value if math.isfinite(value) and value > 0 else None
        except Exception as exc:  # noqa: BLE001 - 现价获取失败不应影响推送
            logger.debug("[EventArbitrageMonitor] %s 现价获取失败: %s", code, exc)
            return None

    # ------------------------------------------------------------------
    # 状态持久化
    # ------------------------------------------------------------------

    @staticmethod
    def _normalize_yyyymmdd(raw: Any) -> str:
        """将 YYYY-MM-DD 或 YYYYMMDD 归一化为 8 位数字串；异常值返回空串。"""
        text = str(raw or "").strip().replace("-", "")[:8]
        return text if len(text) == 8 and text.isdigit() else ""

    def _load_state(self) -> Dict[str, str]:
        if self._seen is not None:
            return self._seen
        seen: Dict[str, str] = {}
        recent_events: List[Dict[str, Any]] = []
        last_scan_at: Optional[str] = None
        try:
            if self.state_path.exists():
                raw = json.loads(self.state_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    if isinstance(raw.get("seen"), dict):
                        seen = {str(k): str(v) for k, v in raw["seen"].items()}
                    if isinstance(raw.get("recent_events"), list):
                        recent_events = [
                            dict(item) for item in raw["recent_events"]
                            if isinstance(item, dict)
                            and item.get("fingerprint")
                            and not self._is_noise(str(item.get("title") or ""))
                        ]
                    if isinstance(raw.get("last_scan_at"), str):
                        last_scan_at = raw["last_scan_at"]
        except (OSError, ValueError) as exc:
            logger.warning("[EventArbitrageMonitor] 状态文件读取失败（按空状态处理）: %s", exc)
        self._seen = seen
        self._recent_events = recent_events
        self._last_scan_at = last_scan_at
        return seen

    def _merge_recent_events(self, fresh: List[_EventItem]) -> None:
        """将本轮富化后的新事件合并进 recent_events（按指纹去重，新优先）。"""
        by_fp: Dict[str, Dict[str, Any]] = {}
        for rec in self._recent_events:
            fp = str(rec.get("fingerprint") or "")
            if fp:
                by_fp[fp] = rec
        for item in fresh:
            by_fp[item.fingerprint] = item.to_record()
        self._recent_events = list(by_fp.values())

    def _save_state(self) -> None:
        if self._seen is None:
            return
        # 清理过期记录，防止文件无限增长（统一 8 位 YYYYMMDD 口径，修复原
        # YYYYMMDD 与 YYYY-MM-DD 字典序比较导致永远不清理的缺陷）
        today = self.now_provider()
        seen_cutoff = (today - timedelta(days=STATE_RETENTION_DAYS)).strftime("%Y%m%d")
        pruned: Dict[str, str] = {}
        for k, v in self._seen.items():
            norm = self._normalize_yyyymmdd(v)
            if norm and norm >= seen_cutoff:
                pruned[k] = norm
        self._seen = pruned

        recent_cutoff = (today - timedelta(days=RECENT_EVENTS_RETENTION_DAYS)).strftime("%Y%m%d")
        kept_recent: List[Dict[str, Any]] = []
        for rec in self._recent_events:
            if self._is_noise(str(rec.get("title") or "")):
                continue
            norm = self._normalize_yyyymmdd(rec.get("notice_date"))
            if norm and norm >= recent_cutoff:
                rec_copy = dict(rec)
                rec_copy["notice_date"] = norm
                if "main_board_eligible" not in rec_copy:
                    rec_copy["main_board_eligible"] = is_main_board_stock(str(rec_copy.get("code") or ""))
                kept_recent.append(rec_copy)
        kept_recent.sort(
            key=lambda r: (str(r.get("notice_date") or ""), str(r.get("fingerprint") or "")),
            reverse=True,
        )
        self._recent_events = kept_recent[:MAX_RECENT_EVENTS]

        payload: Dict[str, Any] = {
            "seen": pruned,
            "last_scan_at": self._last_scan_at,
            "recent_events": self._recent_events,
        }
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
            tmp_path.write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )
            os.replace(tmp_path, self.state_path)
        except OSError as exc:
            logger.warning("[EventArbitrageMonitor] 状态文件写入失败（不影响本轮推送）: %s", exc)

    # ------------------------------------------------------------------
    # 公告获取与过滤
    # ------------------------------------------------------------------

    def _fetch_announcements(
        self, date_str: str, *, cache_closed_day: bool = False
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """拉取指定日期的全市场公告（东财接口）。不抛异常。

        Returns:
            (records, failed)。failed=True 表示这次**因为异常没拿到**，
            与「拿到了、当天确实没有公告」的 ((), False) 区分开。

        cache_closed_day=True 时，命中 self._closed_day_cache 直接返回副本。
        只对已经过去的日子生效——今天的公告还在更新，缓存会漏掉新公告。

        2026-11-28 修：原先失败与「无公告」都返回 []，调用方据此把 [] 写进
        _closed_day_cache，一次网络故障就把那天永久标记为空、之后不再重试。
        第一版修复用实例属性 self._last_fetch_failed 传递状态，但那有两个问题：
        缓存命中路径直接 return 不重置它；而且它是跨调用共享的可变状态，
        _collect_events 逐个日期循环时会互相污染。改为返回值，状态只活在
        一次调用的栈上。
        """
        if cache_closed_day and date_str in self._closed_day_cache:
            return [dict(r) for r in self._closed_day_cache[date_str]], False
        import akshare as ak

        try:
            df = ak.stock_notice_report(symbol="全部", date=date_str)
        except Exception as exc:  # noqa: BLE001 - 网络失败不应拖垮后台任务
            logger.warning(
                "[EventArbitrageMonitor] %s 公告拉取失败: %s", date_str, exc
            )
            return [], True
        if df is None or len(df) == 0:
            return [], False
        records: List[Dict[str, Any]] = []
        for _, row in df.iterrows():
            records.append(
                {
                    "代码": str(row.get("代码", "") or ""),
                    "名称": str(row.get("名称", "") or ""),
                    "公告标题": str(row.get("公告标题", "") or ""),
                    "公告类型": str(row.get("公告类型", "") or ""),
                    "公告日期": str(row.get("公告日期", "") or ""),
                    "网址": str(row.get("网址", "") or ""),
                }
            )
        return records, False

    @staticmethod
    def _is_noise(title: str) -> bool:
        return is_noise_announcement_title(title)

    @classmethod
    def _match_keyword(cls, title: str) -> Optional[str]:
        """返回命中的第一个事件关键词；噪声标题返回 None。"""
        if cls._is_noise(title):
            return None
        for keyword in EVENT_KEYWORDS:
            if keyword in title:
                return keyword
        return None

    def _collect_events(self, scan_dates: List[str]) -> List[_EventItem]:
        events: List[_EventItem] = []
        today_str = self.now_provider().strftime("%Y%m%d")
        for date_str in scan_dates:
            # 只有今天还在滚动更新；更早的日子一次抓完就固定了。
            is_closed_day = date_str != today_str
            records, fetch_failed = self._fetch_announcements(
                date_str, cache_closed_day=is_closed_day)
            if (
                is_closed_day
                and date_str not in self._closed_day_cache
                and not fetch_failed
            ):
                # 深拷贝一层：records 是 dict 列表，调用方（_collect_events）只读，
                # 但 list(records) 只复制外层，内部 dict 仍与缓存共享引用。
                # 测试实测：外部 clear() 会把缓存一起清空。
                self._closed_day_cache[date_str] = [dict(r) for r in records]
            for record in records:
                title = record["公告标题"]
                keyword = self._match_keyword(title)
                if keyword is None:
                    continue
                if not record["代码"] or not record["网址"]:
                    continue
                events.append(
                    _EventItem(
                        code=record["代码"],
                        name=record["名称"],
                        title=title,
                        notice_type=record["公告类型"],
                        notice_date=record["公告日期"] or date_str,
                        url=record["网址"],
                        keyword=keyword,
                    )
                )
        return events

    # ------------------------------------------------------------------
    # 消息构建
    # ------------------------------------------------------------------

    @staticmethod
    def _build_message(events: List[_EventItem]) -> str:
        from src.notification import NotificationBuilder

        lines: List[str] = []
        for item in events[:10]:  # 单条消息最多 10 条，防超长
            board_tag = "" if is_main_board_stock(item.code) else " [非主板/无权限]"
            lines.append(f"**{item.name} ({item.code})** — 命中 [{item.keyword}]{board_tag}")
            lines.append(f"- 公告：{item.title}")
            if item.signal_class == "arbitrage":
                lines.append(
                    f"- 💰 要约价 {item.offer_price:.2f} vs 现价 {item.current_price:.2f}"
                    f"（价差 +{item.spread_pct:.2f}%，部分要约按比例锁定）"
                )
            elif item.signal_class == "speculative":
                lines.append(
                    f"- ⚠️ 市价 {item.current_price:.2f} 已高于要约价 {item.offer_price:.2f}"
                    f"（价差 {item.spread_pct:.2f}%）——投机盘，非套利，不建议参与"
                )
            lines.append(f"- 链接：{item.url}")
            lines.append("")
        if len(events) > 10:
            lines.append(f"…另有 {len(events) - 10} 条，详见东财公告页")
            lines.append("")

        content = "\n".join(lines)
        content += "📋 **参与前四问核查（巴菲特套利框架）**\n" + "\n".join(
            BUFFETT_FOUR_QUESTIONS
        )
        content += "\n\n" + "\n".join(EVENT_CHECKLIST)
        content += "\n" + GRAHAM_FORMULA
        content += "\n\n" + RISK_NOTES
        return NotificationBuilder.build_simple_alert(
            title=f"事件套利监控 | 发现 {len(events)} 条疑似机会",
            content=content,
            alert_type="warning",
        )

    # ------------------------------------------------------------------
    # 主入口
    # ------------------------------------------------------------------

    def run_once(self) -> Dict[str, int]:
        """执行一轮扫描。返回统计 dict（不抛异常，供后台任务安全调用）。"""
        today = self.now_provider()
        scan_dates = [
            (today - timedelta(days=offset)).strftime("%Y%m%d")
            for offset in range(self.lookback_days, -1, -1)
        ]
        stats = {"scanned_dates": len(scan_dates), "events": 0, "notified": 0, "suppressed": 0}

        try:
            events = self._collect_events(scan_dates)
        except Exception as exc:  # noqa: BLE001 - 双保险：采集内部已兜底
            logger.warning("[EventArbitrageMonitor] 事件采集异常: %s", exc)
            return stats
        # 批内去重：同一公告跨扫描日重复返回时只保留一条（同 URL 同代码）
        unique_events: Dict[str, _EventItem] = {}
        for item in events:
            unique_events.setdefault(item.fingerprint, item)
        events = list(unique_events.values())
        stats["events"] = len(events)
        if not events:
            return stats

        seen = self._load_state()
        fresh: List[_EventItem] = []
        for item in events:
            notice_date = item.notice_date.replace("-", "")
            if item.fingerprint in seen and seen[item.fingerprint] == notice_date:
                stats["suppressed"] += 1
                continue
            fresh.append(item)

        if not fresh:
            return stats

        # P2-1 富化：标题提取不到要约价时按需拉取公告正文补提，再取现价 → 价差分类（假套利排除）。
        # 价格获取失败仅降级为 unknown，不影响推送。
        body_fetcher = getattr(self, "notice_body_fetcher", None)
        for item in fresh:
            item.offer_price = extract_offer_price(item.title)
            if item.offer_price is None and callable(body_fetcher) and item.url:
                try:
                    body = body_fetcher(item.url)
                    item.offer_price = extract_offer_price_from_body(body)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("[EventArbitrageMonitor] %s 正文解析异常: %s", item.code, exc)
            if item.offer_price is not None:
                try:
                    item.current_price = self.price_fetcher(item.code)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("[EventArbitrageMonitor] %s 现价获取异常: %s", item.code, exc)
                    item.current_price = None
            item.signal_class, item.spread_pct = classify_signal(
                item.offer_price, item.current_price
            )

        message = self._build_message(fresh)
        dispatched = self._send_notification(message, fresh)
        if dispatched:
            for item in fresh:
                seen[item.fingerprint] = item.notice_date.replace("-", "")
            self._merge_recent_events(fresh)
            self._last_scan_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._save_state()
            stats["notified"] = len(fresh)
        return stats

    def _send_notification(self, message: str, events: List[_EventItem]) -> bool:
        """推送通知；任何异常只记录日志并返回 False（不拖垮任务）。"""
        try:
            from src.notification import NotificationService

            notification_service = self.notifier or NotificationService()
            result = notification_service.send_with_results(
                message,
                route_type="alert",
                severity="warning",
                dedup_key="event_arbitrage:daily",
                cooldown_key="event_arbitrage",
            )
            return bool(getattr(result, "success", False))
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[EventArbitrageMonitor] 通知发送失败（%d 条事件未标记已读）: %s",
                len(events),
                exc,
            )
            return False
