"""Markets, contract months, roll dates and costs for the practice book."""

from dataclasses import dataclass
from datetime import date, timedelta

MONTH_CODES = "FGHJKMNQUVXZ"


@dataclass(frozen=True)
class Market:
    root: str
    exchange: str
    front: str
    cycle: str
    roll_days: int  # calendar days before the delivery month starts; negative is after
    point: float  # dollars per 1.0 of quoted price
    spread: float  # half-spread in price units
    commission: float  # dollars per contract and side
    yearly_pair: bool  # carry against the same month next year

    @property
    def cost(self) -> float:
        return self.spread * self.point + self.commission

    def symbol(self, contract: int) -> str:
        """Yahoo name for a contract given as YYYYMM."""
        return f"{self.root}{MONTH_CODES[contract % 100 - 1]}{contract // 100 % 100:02d}.{self.exchange}"

    def held(self, day: date) -> int:
        """Contract to hold at the close of `day`, as YYYYMM."""
        contract = day.year * 100 + day.month
        while day >= self.roll_date(contract) or MONTH_CODES[contract % 100 - 1] not in self.cycle:
            contract = next_month(contract)
        return contract

    def roll_date(self, contract: int) -> date:
        return date(contract // 100, contract % 100, 1) - timedelta(days=self.roll_days)

    def later(self, contract: int) -> int:
        """The contract that carry is measured against."""
        if self.yearly_pair:
            return contract + 100
        contract = next_month(contract)
        while MONTH_CODES[contract % 100 - 1] not in self.cycle:
            contract = next_month(contract)
        return contract


def next_month(contract: int) -> int:
    return contract + 1 if contract % 100 < 12 else contract + 89


def _financial(root, exchange, front, roll_days, point, spread, commission):
    return Market(root, exchange, front, "HMUZ", roll_days, point, spread, commission, False)


def _commodity(root, exchange, front, cycle, roll_days, point, spread, commission):
    return Market(root, exchange, front, cycle, roll_days, point, spread, commission, True)


MARKETS = {
    "SP500": _financial("ES", "CME", "ES=F", -5, 5, 0.13, 0.62),
    "NASDAQ": _financial("NQ", "CME", "NQ=F", -5, 2, 0.24, 0.62),
    "US5": _financial("ZF", "CBT", "ZF=F", 7, 1000, 0.0039, 1.51),
    "US10": _financial("ZN", "CBT", "ZN=F", 7, 1000, 0.008, 1.67),
    "US20": _financial("ZB", "CBT", "ZB=F", 7, 1000, 0.016, 1.74),
    "EUR": _financial("6E", "CME", "6E=F", -5, 125_000, 2.9e-5, 2.47),
    "GBP": _financial("6B", "CME", "6B=F", -5, 62_500, 6.1e-5, 2.47),
    "JPY": _financial("6J", "CME", "6J=F", -5, 12_500_000, 2.7e-7, 2.47),
    "AUD": _financial("6A", "CME", "6A=F", -5, 100_000, 3.3e-5, 2.47),
    "CAD": _financial("6C", "CME", "6C=F", -5, 100_000, 3.0e-5, 2.47),
    "CHF": _financial("6S", "CME", "6S=F", -5, 125_000, 5.8e-5, 1.5),
    "MXP": _financial("6M", "CME", "6M=F", -5, 500_000, 5.5e-6, 2.47),
    "GOLD": _commodity("GC", "CMX", "GC=F", "GJMQZ", 10, 10, 0.088, 0.77),
    "SILVER": _commodity("SI", "CMX", "SI=F", "HKNUZ", 10, 1000, 0.004, 1.27),
    "COPPER": _commodity("HG", "CMX", "HG=F", "HKNUZ", 10, 25_000, 0.00047, 2.47),
    "CRUDE": _commodity("CL", "NYM", "CL=F", "HMUZ", 25, 500, 0.024, 2.07),
    "GAS": _commodity("NG", "NYM", "NG=F", "HMUZ", 15, 10_000, 0.0011, 2.47),
    "HEATOIL": _commodity("HO", "NYM", "HO=F", "HMUZ", 15, 42_000, 0.00034, 2.37),
    "CORN": _commodity("ZC", "CBT", "ZC=F", "HKNZ", 10, 50, 0.16, 2.97),
    "SOYBEAN": _commodity("ZS", "CBT", "ZS=F", "HKNX", 10, 50, 0.17, 2.97),
    "WHEAT": _commodity("ZW", "CBT", "ZW=F", "HKNUZ", 10, 50, 0.16, 2.97),
    "CATTLE": _commodity("LE", "CME", "LE=F", "GJMQVZ", 5, 400, 0.024, 2.97),
    "SUGAR": _commodity("SB", "NYB", "SB=F", "HKNV", 15, 1120, 0.005, 2.97),
}
