"""执行引擎：把目标组合权重变成券商账户里的真实持仓

流程（对齐栀染文章执行模块三层）：
1. 信号 → MWU 目标权重（上层 ETFMWU / run_live 提供）
2. 离散优化 → 整数手目标持仓（sizer.integer_lot_allocate）
3. 订单执行 → 先卖后买、按限价提交、轮询成交、对账

关键设计：
- MarketClock：A 股交易时段判定（9:30-11:30 / 13:00-15:00），
  收盘后/非交易时段拒绝下单（用户偏好：只在交易时段提醒/执行）。
- 先卖后买：先提交所有卖出，再提交买入，避免现金不足。
- 单一标的波动容忍：目标市值 5% 以内的偏离不动（减少无谓交易与佣金）。
- OrderSplitter：拆单（文章要点三）。1 万本金下单笔 < 一手，实际
  用不到；资金放大后按 N 段 / 时间段拆分，接口已预留。
"""

from __future__ import annotations

import datetime as _dt
import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

from .broker import (
    AbstractBroker,
    BrokerError,
    Order,
    OrderStatus,
    PaperBroker,
    Position,
    Side,
)
from .sizer import Target, integer_lot_allocate


class MarketClock:
    """A 股交易时段判定（含 11:30-13:00 午休）"""

    def __init__(self, tz_offset_hours: int = 0):
        self._offset = tz_offset_hours  # 本地时区偏移，默认按本机时间

    def is_open(self, now: Optional[_dt.datetime] = None) -> bool:
        now = now or _dt.datetime.now()
        if now.weekday() >= 5:
            return False
        t = now.time()
        # 2026-11-27 修：原先两段都用闭区间 `<=`，导致 11:30:00 与 15:00:00
        # 整点仍判定为开市（实测 got=True）。这两个时刻是收盘瞬间，之后不再
        # 接受委托，应当已属闭市。改为半开区间 [start, end)。
        # 原有测试只覆盖 10:00 / 12:00 / 20:00 / 周日，全部落在区间内部，
        # 所以这个边界偏差一直没被发现。
        morning = _dt.time(9, 30) <= t < _dt.time(11, 30)
        afternoon = _dt.time(13, 0) <= t < _dt.time(15, 0)
        return morning or afternoon


@dataclass
class TradeAction:
    """一次调仓产生的动作记录（供日志/审计/复盘）"""

    timestamp: str
    kind: str                       # rebalance / risk_skip / noop
    message: str
    orders: list[Order] = field(default_factory=list)


@dataclass
class ExecutorConfig:
    broker: AbstractBroker = field(default_factory=PaperBroker)
    total_value: float = 10_000.0   # 调仓基准总市值
    tolerance: float = 0.05          # 目标市值 5% 偏离容忍
    lot_buffer: float = 0.98         # 现金缓冲
    max_single_position: float = 0.6  # 单标的权重上限（1 万本金硬约束）
    defensive_symbol: Optional[str] = None   # 防御资产（债券 ETF 申报单位不同）
    defensive_lot_size: int = 10             # 债券 ETF 申报单位（10 张/手）
    lot_size: int = 100                      # 普通 ETF 申报单位
    logger: Optional[logging.Logger] = None


class OrderSplitter:
    """拆单器（文章要点三：拆单）

    1 万本金单笔不足一手，默认 1 段即整单；资金放大后按 n_slices
    等分并在每段间隔执行，降低大单对盘口的冲击。
    """

    def __init__(self, n_slices: int = 1, interval_seconds: float = 0.0):
        self.n_slices = max(1, int(n_slices))
        self.interval = float(interval_seconds)

    def split(self, symbol: str, side: Side, quantity: int, price: float,
              lot_size: int = 1) -> list[Order]:
        """按段数拆单，每段必须落在整手上。

        2026-11-27 修：原先直接 quantity // n_slices 均分，完全不管整手——
        实测 9800 拆 3 段得 [3267, 3267, 3266]，150 拆 2 段得 [75, 75]，
        100 拆 3 段得 [34, 33, 33]。A 股买入必须是 100 股整数倍，这些订单
        到交易所会被直接拒单。当前默认 n_slices=1（不拆）所以生产未触发，
        但文档明确写了「资金放大后按 n_slices 等分」，一旦启用就是非法单。

        lot_size=1 时行为与旧版一致（不做对齐），调用方传 100/10 才生效。
        """
        if quantity <= 0:
            return [Order(symbol, side, quantity, price)]
        if self.n_slices <= 1 or lot_size <= 1:
            return [Order(symbol, side, quantity, price)]

        total_lots = quantity // lot_size
        # 手数不足以分段时退回整单，避免产出 0 手订单。
        if total_lots < self.n_slices:
            return [Order(symbol, side, quantity, price)]

        base_lots = total_lots // self.n_slices
        rem_lots = total_lots % self.n_slices
        out: list[Order] = []
        for i in range(self.n_slices):
            lots = base_lots + (1 if i < rem_lots else 0)
            if lots > 0:
                out.append(Order(symbol, side, lots * lot_size, price))
        # 不足一手无法整除的零头并入最后一段，保证总量守恒。
        leftover = quantity - total_lots * lot_size
        if leftover > 0 and out:
            last = out[-1]
            out[-1] = Order(last.symbol, last.side, last.quantity + leftover, last.price)
        return out


class Executor:
    """组合执行引擎：目标权重 → 整数手 → 订单 → 对账"""

    def __init__(self, cfg: ExecutorConfig):
        self.cfg = cfg
        self.broker = cfg.broker
        self.logger = cfg.logger or logging.getLogger("executor")
        self.clock = MarketClock()
        self.splitter = OrderSplitter()

    # ── 对外主入口 ───────────────────────────────

    def rebalance(
        self,
        target_weights: dict[str, float],
        prices: dict[str, float],
        now: Optional[_dt.datetime] = None,
        allow_outside_hours: bool = False,
    ) -> TradeAction:
        """按目标权重调仓

        Args:
            target_weights: {symbol: weight}（未归一化即可）
            prices: {symbol: 参考成交价}
            now: 当前时间（测试注入）
            allow_outside_hours: 交易时段外是否仍允许执行（默认否）
        """
        if not target_weights:
            return TradeAction(_ts(now), "noop", "目标组合为空，跳过调仓")

        if not allow_outside_hours and not self.clock.is_open(now):
            return TradeAction(
                _ts(now), "risk_skip",
                "非交易时段（A 股 9:30-11:30 / 13:00-15:00），跳过调仓",
            )

        # 1) 账户快照
        account = self.broker.get_account()
        current = {p.symbol: Position(p.symbol, p.quantity, p.avail_quantity, p.cost_price)
                   for p in account.positions}

        # 2) 离散优化：目标权重 → 整数手目标持仓
        targets = [
            Target(
                sym,
                w,
                prices.get(sym, 0.0),
                lot_size=(
                    self.cfg.defensive_lot_size
                    if sym == self.cfg.defensive_symbol
                    else self.cfg.lot_size
                ),
            )
            for sym, w in target_weights.items()
            if prices.get(sym, 0.0) > 0
        ]
        if not targets:
            return TradeAction(_ts(now), "risk_skip", "目标标的无有效行情，跳过")

        alloc = integer_lot_allocate(
            targets,
            cash=account.cash,
            current=current,
            total_value=self.cfg.total_value,
            lot_buffer=self.cfg.lot_buffer,
            extra_prices=prices,
        )

        # 3) 风控：单标的权重上限
        # 2026-11-27 修：原先这里只打一条「截断」日志，却没有改动 alloc——
        # 实测目标权重 0.95、上限 0.60 时实际建到 98.1%，日志照样打印
        # 「单标的 AAA 权重 98.0% 超上限 60%，截断」。max_single_position 的
        # 注释写的是「1 万本金硬约束」，但它一直只是个软警告。
        # 现在真的截断：按上限折算目标市值，向下取整到手，并同步 target_quantity
        # （下游 4b 买入用的是 target_quantity，只改 target_value 不会生效）。
        # 分母口径：account 是调仓前快照，直接拿它算 6000/10000=60.0% 会判定通过，
        # 而调仓后真实总资产因手续费只有 9988.88，实际权重 60.07%。
        # 这里用「按目标持仓估算的调仓后总资产」再留 0.2% 手续费余量，宁可略紧。
        # 调仓后总资产 = 调仓后现金 + 调仓后持仓市值。alloc.cash_left 已经是
        # 「扣掉买入成本后的现金」，所以不能再用 account.cash（那是调仓前的）。
        # 一开始我写成 account.cash + 目标持仓市值，实测 10000+9800=19800，
        # 分母被放大近一倍，截断等于没截（权重反而升到 98%）。
        _est_total = alloc.cash_left + sum(
            _q * prices.get(_sym, 0.0)
            for _sym, _q in alloc.target_quantity.items()
        )
        _denom = (_est_total * 0.998) if _est_total > 0 else alloc.total_value
        if _denom > 0:
            for sym, value in list(alloc.target_value.items()):
                w = value / _denom
                if w <= self.cfg.max_single_position:
                    continue
                price = prices.get(sym, 0.0)
                lot = (
                    self.cfg.defensive_lot_size
                    if sym == self.cfg.defensive_symbol
                    else self.cfg.lot_size
                )
                if price <= 0 or lot <= 0:
                    # 无有效价格时无法折算手数；把目标清零比放任超限更安全。
                    capped_qty = 0
                    capped_value = 0.0
                else:
                    capped_value = _denom * self.cfg.max_single_position
                    capped_qty = int(capped_value / price // lot) * lot
                    # 整手 floor 之后仍可能因分母估算误差略微越界，逐手递减兜底。
                    while capped_qty > 0 and capped_qty * price > _denom * self.cfg.max_single_position:
                        capped_qty -= lot
                    capped_value = capped_qty * price
                self.logger.warning(
                    "单标的 %s 权重 %.1f%% 超上限 %.0f%%，截断至 %d 股（%.1f%%）",
                    sym, w * 100, self.cfg.max_single_position * 100,
                    capped_qty,
                    (capped_value / _denom * 100) if _denom > 0 else 0.0,
                )
                if capped_qty <= 0:
                    alloc.target_value.pop(sym, None)
                    alloc.target_quantity.pop(sym, None)
                else:
                    alloc.target_value[sym] = capped_value
                    alloc.target_quantity[sym] = capped_qty

        # 4) 先卖后买：计算每标的目标 diff
        orders: list[Order] = []
        # 4a) 卖出
        for sym, pos in current.items():
            tgt_qty = alloc.target_quantity.get(sym, 0)
            diff = pos.quantity - tgt_qty
            if diff <= 0:
                continue
            if pos.avail_quantity < diff:
                diff = pos.avail_quantity
            if diff <= 0:
                continue
            price = prices.get(sym, 0.0)
            if price <= 0:
                continue
            orders.extend(self.splitter.split(sym, Side.SELL, diff, price, lot_size=self.cfg.defensive_lot_size if sym == self.cfg.defensive_symbol else self.cfg.lot_size))

        # 4b) 买入（含 5% 容忍：已有持仓且偏离小则不买）
        for sym, tgt_qty in alloc.target_quantity.items():
            if tgt_qty <= 0:
                continue
            cur_qty = current.get(sym).quantity if current.get(sym) else 0
            diff = tgt_qty - cur_qty
            if diff <= 0:
                continue
            price = prices.get(sym, 0.0)
            if price <= 0:
                continue
            # 容忍：目标市值与当前市值偏离 < 5% 且已有持仓 → 不动
            if cur_qty > 0:
                tgt_val = tgt_qty * price
                cur_val = cur_qty * price
                if abs(tgt_val - cur_val) / max(tgt_val, 1e-9) < self.cfg.tolerance:
                    continue
            orders.extend(self.splitter.split(sym, Side.BUY, diff, price, lot_size=self.cfg.defensive_lot_size if sym == self.cfg.defensive_symbol else self.cfg.lot_size))

        if not orders:
            return TradeAction(_ts(now), "noop", "目标与当前一致，无需调仓")

        # 5) 提交订单（先卖后买已保证卖出先入列）
        # 2026-11-30 修：原先只捕获 BrokerError。Executor 是通用执行器，
        # AbstractBroker 的子类（将来接实盘）可以抛任意异常；实测自定义 broker
        # 在第一单抛 ValueError 时异常直接冒泡——后续订单全部没下，账户停在
        # 「卖出了但没买入」的裸空状态，第 6 步的对账也不会执行。
        # 改为捕获 Exception：逐单记录失败并继续，保证「能下的都下了」，
        # 且对账一定跑。失败笔数计入返回消息。
        filled: list[Order] = []
        failed: list[str] = []
        for o in orders:
            try:
                self.broker.send_order(o)
                filled.append(o)
                self.logger.info(
                    "下单 %s %s %d 股 @ %.3f (ref=%s)",
                    o.side.value, o.symbol, o.quantity, o.price, o.broker_ref,
                )
            except BrokerError as e:
                self.logger.error("下单失败 %s %s: %s", o.side.value, o.symbol, e)
                failed.append(f"{o.side.value} {o.symbol}: {e}")
            except Exception as e:  # noqa: BLE001 - 单笔失败不应中断整轮调仓
                self.logger.exception(
                    "下单异常 %s %s: %s", o.side.value, o.symbol, e
                )
                failed.append(f"{o.side.value} {o.symbol}: {type(e).__name__}: {e}")

        # 6) 对账：拿 alloc 的目标持仓与实际账户比对，差异记 warning
        self.reconcile(expected=dict(alloc.target_quantity))

        summary = f"调仓完成：{len(filled)} 笔委托"
        if failed:
            summary += f"，{len(failed)} 笔失败"
        return TradeAction(
            _ts(now), "rebalance",
            summary,
            orders=filled,
        )

    # ── 对账 ─────────────────────────────────────

    def reconcile(self, expected: Optional[dict[str, int]] = None) -> dict[str, dict[str, int]]:
        """核对账户实际持仓与期望持仓，返回差异。

        2026-11-27 修：原先这个方法只打一条 debug 日志就返回，完全没有比对。
        rebalance() 第 6 步注释写着「对账」并调用它，调用方会以为持仓已经核实
        过——实际什么都没查。实盘里「下单成功」不等于「成交」，不回读账户就
        无法发现部分成交/废单。

        Args:
            expected: 期望持仓 {symbol: qty}；None 时只做账户快照记录。

        Returns:
            {symbol: {"expected": n, "actual": n}}，仅含不一致的标的。
        """
        account = self.broker.get_account()
        actual = {p.symbol: p.quantity for p in account.positions if p.quantity != 0}
        self.logger.debug("对账：现金 %.2f，持仓 %s", account.cash, actual)

        if expected is None:
            return {}

        diffs: dict[str, dict[str, int]] = {}
        for sym in set(expected) | set(actual):
            want = int(expected.get(sym, 0))
            got = int(actual.get(sym, 0))
            if want != got:
                diffs[sym] = {"expected": want, "actual": got}

        if diffs:
            # 实盘「委托已下」不等于「已成交」：部分成交、废单、涨跌停都会留下
            # 差异。这里用 warning 而不是 error——差异是事实，不代表流程失败，
            # 但必须让人看见。
            self.logger.warning("对账发现 %d 处持仓不一致：%s", len(diffs), diffs)
        return diffs

    # ── 状态查询 ─────────────────────────────────

    def snapshot(self) -> dict:
        acc = self.broker.get_account()
        return {
            "cash": acc.cash,
            "positions": {p.symbol: p.quantity for p in acc.positions},
        }


def _ts(now: Optional[_dt.datetime] = None) -> str:
    return (now or _dt.datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
