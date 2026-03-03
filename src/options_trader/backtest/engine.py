from __future__ import annotations

import pandas as pd

from options_trader.options.pricing import bs_price


def _spread_mark(spot: float, trade, t: float, r: float = 0.04, iv: float = 0.20) -> float:
    ll = trade.long_leg
    sl = trade.short_leg
    p_long = bs_price(spot, ll.strike, t, r, iv, ll.option_type)
    p_short = bs_price(spot, sl.strike, t, r, iv, sl.option_type)
    return (p_long - p_short) * 100 * ll.qty


def run_backtest(
    symbol: str,
    bars: pd.DataFrame,
    strategy,
    initial_cash: float = 2000.0,
    commission_per_contract: float = 0.65,
    slippage_pct_mid: float = 0.10,
    max_risk_per_trade_pct: float = 0.02,
    provider=None,
    trade_every_n_days: int = 2,
    min_contract_risk: float = 5.0,
    max_contracts: int = 10,
) -> pd.DataFrame:
    cash = initial_cash
    rows = []

    for i in range(120, len(bars) - 1):
        if cash <= 0:
            rows.append({"date": bars.index[i + 1], "equity": cash, "action": "stopped", "pnl": 0.0})
            continue
        if i % max(1, trade_every_n_days) != 0:
            rows.append({"date": bars.index[i + 1], "equity": cash, "action": "hold", "pnl": 0.0})
            continue

        hist = bars.iloc[: i + 1]
        date0 = pd.Timestamp(bars.index[i]).strftime("%Y-%m-%d")
        date1 = pd.Timestamp(bars.index[i + 1]).strftime("%Y-%m-%d")

        trade = None
        if provider is not None:
            try:
                spot0 = float(hist["close"].iloc[-1])
                expiry = provider.pick_expiry_at(symbol, date0, 14, 45)
                calls, puts = provider.get_option_chain_at(symbol, expiry, date0, spot=spot0)
                trade = strategy.propose_trade(symbol, hist, expiry=expiry, calls=calls, puts=puts, target_delta=0.35)
            except Exception:
                trade = strategy.propose_trade(symbol, hist)
        else:
            trade = strategy.propose_trade(symbol, hist)

        if trade is None:
            rows.append({"date": bars.index[i + 1], "equity": cash, "action": "hold", "pnl": 0.0})
            continue

        # entry from strategy-derived premium
        mid0 = trade.net_debit()

        # try provider historical closes for next-day leg valuation
        mid1 = None
        if provider is not None and hasattr(provider, "get_option_close_on"):
            llc = trade.long_leg.contract_symbol
            slc = trade.short_leg.contract_symbol
            if llc and slc:
                try:
                    ll_next = provider.get_option_close_on(llc, date1)
                    sl_next = provider.get_option_close_on(slc, date1)
                    if ll_next is not None and sl_next is not None:
                        mid1 = (float(ll_next) - float(sl_next)) * 100 * trade.long_leg.qty
                except Exception:
                    mid1 = None

        if mid1 is None:
            spot0 = float(bars["close"].iloc[i])
            spot1 = float(bars["close"].iloc[i + 1])
            _ = spot0
            mid1 = _spread_mark(spot1, trade, t=29 / 365)

        entry = max(0.0, float(mid0) * (1 + slippage_pct_mid))
        exitv = max(0.0, float(mid1) * (1 - slippage_pct_mid))

        if entry <= 0:
            rows.append({"date": bars.index[i + 1], "equity": cash, "action": "skip", "pnl": 0.0})
            continue

        per_contract_risk = max(trade.max_loss(), float(min_contract_risk))
        risk_budget = max(cash * max_risk_per_trade_pct, 0.0)
        qty = int(risk_budget // per_contract_risk)
        qty = min(qty, int(max_contracts))
        if qty < 1:
            rows.append({"date": bars.index[i + 1], "equity": cash, "action": "risk_skip", "pnl": 0.0})
            continue

        gross = (exitv - entry) * qty
        commissions = (2 * 2 * commission_per_contract) * qty
        pnl = gross - commissions
        pnl = max(-trade.max_loss() * qty, min(trade.max_profit() * qty, pnl))

        cash += pnl
        rows.append(
            {
                "date": bars.index[i + 1],
                "equity": cash,
                "action": trade.direction,
                "qty": qty,
                "pnl": pnl,
                "entry_debit": entry,
                "exit_value": exitv,
                "max_loss": trade.max_loss(),
                "max_profit": trade.max_profit(),
                "entry_date": date0,
                "exit_date": date1,
            }
        )

    return pd.DataFrame(rows).set_index("date")
