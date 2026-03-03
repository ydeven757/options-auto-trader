from dataclasses import dataclass


@dataclass
class OptionLeg:
    symbol: str
    expiry: str
    strike: float
    option_type: str  # call|put
    side: str         # buy|sell
    premium: float    # per share
    qty: int = 1
    contract_symbol: str | None = None


@dataclass
class VerticalSpread:
    underlying: str
    direction: str  # bullish|bearish
    long_leg: OptionLeg
    short_leg: OptionLeg

    def net_debit(self) -> float:
        return (self.long_leg.premium - self.short_leg.premium) * 100 * self.long_leg.qty

    def max_loss(self) -> float:
        return max(0.0, self.net_debit())

    def width(self) -> float:
        return abs(self.long_leg.strike - self.short_leg.strike)

    def max_profit(self) -> float:
        return max(0.0, self.width() * 100 * self.long_leg.qty - self.net_debit())
