# -*- coding: utf-8 -*-
"""
===================================
BaostockFetcher - 备用数据源 2 (Priority 3)
===================================

数据来源：证券宝（Baostock）
特点：免费、无需 Token、需要登录管理
优点：稳定、无配额限制

关键策略：
1. 管理 bs.login() 和 bs.logout() 生命周期
2. 使用上下文管理器防止连接泄露
3. 失败后指数退避重试
"""

import logging
import os
import re
import socket
import threading
from contextlib import contextmanager
from datetime import datetime
from typing import Optional, Generator

import pandas as pd
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)

from .base import (
    BaseFetcher,
    DataFetchError,
    STANDARD_COLUMNS,
    is_bse_code,
    normalize_stock_code,
    _is_hk_market,
)

logger = logging.getLogger(__name__)

_BAOSTOCK_IO_LOCK = threading.RLock()
_BAOSTOCK_DEFAULT_TIMEOUT = 20.0


def _run_baostock_with_timeout(fn, timeout: float, op_name: str):
    """在守护线程中带局部 socket 超时执行阻塞 Baostock I/O，防止远端无响应永久卡死。"""
    eff_timeout = max(0.05, float(timeout))
    result: list = []
    err: list[BaseException] = []

    def _worker() -> None:
        prev_to = socket.getdefaulttimeout()
        socket.setdefaulttimeout(min(eff_timeout, 15.0))
        try:
            result.append(fn())
        except BaseException as exc:  # noqa: BLE001
            err.append(exc)
        finally:
            socket.setdefaulttimeout(prev_to)

    worker = threading.Thread(target=_worker, daemon=True)
    worker.start()
    worker.join(timeout=eff_timeout)
    if worker.is_alive():
        raise TimeoutError(f"Baostock {op_name} 超时 (>{eff_timeout:.1f}s)")
    if err:
        raise err[0]
    return result[0] if result else None


def _is_us_code(stock_code: str) -> bool:
    """
    判断代码是否为美股
    
    美股代码规则：
    - 1-5个大写字母，如 'AAPL', 'TSLA'
    - 可能包含 '.'，如 'BRK.B'
    """
    code = stock_code.strip().upper()
    return bool(re.match(r'^[A-Z]{1,5}(\.[A-Z])?$', code))


class BaostockFetcher(BaseFetcher):
    """
    Baostock 数据源实现
    
    优先级：3
    数据来源：证券宝 Baostock API
    
    关键策略：
    - 使用上下文管理器管理连接生命周期
    - 每次请求都重新登录/登出，防止连接泄露
    - 失败后指数退避重试
    
    Baostock 特点：
    - 免费、无需注册
    - 需要显式登录/登出
    - 数据更新略有延迟（T+1）
    """
    
    name = "BaostockFetcher"
    priority = int(os.getenv("BAOSTOCK_PRIORITY", "3"))
    
    def __init__(self, timeout: float = _BAOSTOCK_DEFAULT_TIMEOUT):
        """初始化 BaostockFetcher"""
        self._bs_module = None
        self._timeout = float(timeout) if timeout and timeout > 0 else _BAOSTOCK_DEFAULT_TIMEOUT

    def _get_baostock(self):
        """
        延迟加载 baostock 模块
        
        只在首次使用时导入，避免未安装时报错
        """
        if self._bs_module is None:
            import baostock as bs
            self._bs_module = bs
        return self._bs_module
    
    @contextmanager
    def _baostock_session(self) -> Generator:
        """
        Baostock 连接上下文管理器
        
        确保：
        1. 串行保护单连接会话，避免并发 login/logout 互相踩踏
        2. 登录与登出均受硬超时保护，防止远端卡死拖垮整条分析/调度链路
        3. 退出上下文或异常时自动登出
        """
        bs = self._get_baostock()
        acquired = _BAOSTOCK_IO_LOCK.acquire(timeout=self._timeout)
        if not acquired:
            raise DataFetchError(f"Baostock 会话锁等待超时 (>{self._timeout:.1f}s)")
        logged_in = False

        try:
            try:
                login_result = _run_baostock_with_timeout(bs.login, self._timeout, "login")
            except TimeoutError as exc:
                raise DataFetchError(str(exc)) from exc

            if login_result.error_code != '0':
                raise DataFetchError(f"Baostock 登录失败: {login_result.error_msg}")

            logged_in = True
            logger.debug("Baostock 登录成功")

            yield bs

        finally:
            try:
                if logged_in:
                    logout_result = _run_baostock_with_timeout(
                        bs.logout, min(self._timeout, 5.0), "logout"
                    )
                    if logout_result and logout_result.error_code == '0':
                        logger.debug("Baostock 登出成功")
                    elif logout_result is not None:
                        logger.warning(f"Baostock 登出异常: {logout_result.error_msg}")
            except Exception as e:
                logger.warning(f"Baostock 登出时发生错误: {e}")
            finally:
                _BAOSTOCK_IO_LOCK.release()
    
    def _convert_stock_code(self, stock_code: str) -> str:
        """
        转换股票代码为 Baostock 格式
        
        Baostock 要求的格式：
        - 沪市：sh.600519
        - 深市：sz.000001
        
        Args:
            stock_code: 原始代码，如 '600519', '000001'
            
        Returns:
            Baostock 格式代码，如 'sh.600519', 'sz.000001'
        """
        raw_code = stock_code.strip()
        upper = raw_code.upper()

        # HK stocks are not supported by Baostock
        if _is_hk_market(raw_code):
            raise DataFetchError(f"BaostockFetcher 不支持港股 {raw_code}，请使用 AkshareFetcher")

        # 保留既有小写 baostock 格式输入的内部容错，但用户配置仍推荐 6 位裸代码。
        if raw_code.startswith(('sh.', 'sz.')):
            return raw_code.lower()

        exchange_hint = None
        if upper.startswith(('SH', 'SS')) or upper.endswith(('.SH', '.SS')):
            exchange_hint = 'sh'
        elif upper.startswith('SZ') or upper.endswith('.SZ'):
            exchange_hint = 'sz'

        code = normalize_stock_code(raw_code)

        if exchange_hint in ('sh', 'sz') and code.isdigit() and len(code) == 6:
            return f"{exchange_hint}.{code}"
        
        # ETF: Shanghai ETF (51xx, 52xx, 56xx, 58xx) -> sh; Shenzhen ETF (15xx, 16xx, 18xx) -> sz
        if len(code) == 6:
            if code.startswith(('51', '52', '56', '58')):
                return f"sh.{code}"
            if code.startswith(('15', '16', '18')):
                return f"sz.{code}"

        # 根据代码前缀判断市场
        if code.startswith(('600', '601', '603', '605', '688')):
            return f"sh.{code}"
        elif code.startswith(('000', '001', '002', '003', '300', '301')):
            return f"sz.{code}"
        else:
            logger.warning(f"无法确定股票 {code} 的市场，默认使用深市")
            return f"sz.{code}"
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        before_sleep=before_sleep_log(logger, logging.WARNING),
    )
    def _fetch_raw_data(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        从 Baostock 获取原始数据
        
        使用 query_history_k_data_plus() 获取日线数据
        
        流程：
        1. 检查是否为美股（不支持）
        2. 使用上下文管理器管理连接
        3. 转换股票代码格式
        4. 调用 API 查询数据
        5. 将结果转换为 DataFrame
        """
        # 美股不支持，抛出异常让 DataFetcherManager 切换到其他数据源
        if _is_us_code(stock_code):
            raise DataFetchError(f"BaostockFetcher 不支持美股 {stock_code}，请使用 AkshareFetcher 或 YfinanceFetcher")

        # 港股不支持，抛出异常让 DataFetcherManager 切换到其他数据源
        if _is_hk_market(stock_code):
            raise DataFetchError(f"BaostockFetcher 不支持港股 {stock_code}，请使用 AkshareFetcher")

        # 北交所不支持，抛出异常让 DataFetcherManager 切换到其他数据源
        if is_bse_code(stock_code):
            raise DataFetchError(
                f"BaostockFetcher 不支持北交所 {stock_code}，将自动切换其他数据源"
            )
        
        # 转换代码格式
        bs_code = self._convert_stock_code(stock_code)
        
        logger.debug(f"调用 Baostock query_history_k_data_plus({bs_code}, {start_date}, {end_date})")
        
        with self._baostock_session() as bs:
            try:
                def _query_daily():
                    # 查询日线数据（adjustflag: 1-后复权，2-前复权，3-不复权）
                    rs = bs.query_history_k_data_plus(
                        code=bs_code,
                        fields="date,open,high,low,close,volume,amount,pctChg",
                        start_date=start_date,
                        end_date=end_date,
                        frequency="d",
                        adjustflag="2",
                    )
                    if rs.error_code != '0':
                        raise DataFetchError(f"Baostock 查询失败: {rs.error_msg}")
                    rows = []
                    while rs.next():
                        rows.append(rs.get_row_data())
                    return rows, rs.fields

                data_list, fields = _run_baostock_with_timeout(
                    _query_daily, self._timeout, "query_history_k_data_plus"
                )
                if not data_list:
                    raise DataFetchError(f"Baostock 未查询到 {stock_code} 的数据")

                df = pd.DataFrame(data_list, columns=fields)

                return df

            except Exception as e:
                if isinstance(e, DataFetchError):
                    raise
                raise DataFetchError(f"Baostock 获取数据失败: {e}") from e
    
    def _normalize_data(self, df: pd.DataFrame, stock_code: str) -> pd.DataFrame:
        """
        标准化 Baostock 数据
        
        Baostock 返回的列名：
        date, open, high, low, close, volume, amount, pctChg
        
        需要映射到标准列名：
        date, open, high, low, close, volume, amount, pct_chg
        """
        df = df.copy()
        
        # 列名映射（只需要处理 pctChg）
        column_mapping = {
            'pctChg': 'pct_chg',
        }
        
        df = df.rename(columns=column_mapping)
        
        # 数值类型转换（Baostock 返回的都是字符串）
        numeric_cols = ['open', 'high', 'low', 'close', 'volume', 'amount', 'pct_chg']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # 添加股票代码列
        df['code'] = stock_code
        
        # 只保留需要的列
        keep_cols = ['code'] + STANDARD_COLUMNS
        existing_cols = [col for col in keep_cols if col in df.columns]
        df = df[existing_cols]
        
        return df

    def get_stock_name(self, stock_code: str) -> Optional[str]:
        """
        获取股票名称
        
        使用 Baostock 的 query_stock_basic 接口获取股票基本信息
        
        Args:
            stock_code: 股票代码
            
        Returns:
            股票名称，失败返回 None
        """
        # 检查缓存
        if hasattr(self, '_stock_name_cache') and stock_code in self._stock_name_cache:
            return self._stock_name_cache[stock_code]
        
        # 初始化缓存
        if not hasattr(self, '_stock_name_cache'):
            self._stock_name_cache = {}
        
        try:
            bs_code = self._convert_stock_code(stock_code)
            
            with self._baostock_session() as bs:
                def _query_name():
                    rs = bs.query_stock_basic(code=bs_code)
                    if rs.error_code != '0':
                        return [], []
                    rows = []
                    while rs.next():
                        rows.append(rs.get_row_data())
                    return rows, rs.fields

                data_list, fields = _run_baostock_with_timeout(
                    _query_name, self._timeout, "query_stock_basic"
                )
                if data_list:
                    name_idx = fields.index('code_name') if 'code_name' in fields else None
                    if name_idx is not None and len(data_list[0]) > name_idx:
                        name = data_list[0][name_idx]
                        self._stock_name_cache[stock_code] = name
                        logger.debug(f"Baostock 获取股票名称成功: {stock_code} -> {name}")
                        return name
                
        except Exception as e:
            logger.warning(f"Baostock 获取股票名称失败 {stock_code}: {e}")
        
        return None
    
    def get_stock_list(self) -> Optional[pd.DataFrame]:
        """
        获取股票列表
        
        使用 Baostock 的 query_stock_basic 接口获取全部股票列表
        
        Returns:
            包含 code, name 列的 DataFrame，失败返回 None
        """
        try:
            with self._baostock_session() as bs:
                def _query_list():
                    rs = bs.query_stock_basic()
                    if rs.error_code != '0':
                        return [], []
                    rows = []
                    while rs.next():
                        rows.append(rs.get_row_data())
                    return rows, rs.fields

                data_list, fields = _run_baostock_with_timeout(
                    _query_list, self._timeout, "query_stock_basic_all"
                )
                if data_list:
                    df = pd.DataFrame(data_list, columns=fields)
                    df['code'] = df['code'].apply(lambda x: x.split('.')[1] if '.' in x else x)
                    df = df.rename(columns={'code_name': 'name'})
                    if not hasattr(self, '_stock_name_cache'):
                        self._stock_name_cache = {}
                    for _, row in df.iterrows():
                        self._stock_name_cache[row['code']] = row['name']
                    logger.info(f"Baostock 获取股票列表成功: {len(df)} 条")
                    return df[['code', 'name']]
                
        except Exception as e:
            logger.warning(f"Baostock 获取股票列表失败: {e}")
        
        return None


if __name__ == "__main__":
    # 测试代码
    logging.basicConfig(level=logging.DEBUG)
    
    fetcher = BaostockFetcher()
    
    try:
        # 测试历史数据
        df = fetcher.get_daily_data('600519')  # 茅台
        print(f"获取成功，共 {len(df)} 条数据")
        print(df.tail())
        
        # 测试股票名称
        name = fetcher.get_stock_name('600519')
        print(f"股票名称: {name}")
        
    except Exception as e:
        print(f"获取失败: {e}")
