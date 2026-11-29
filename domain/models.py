"""
Domain Layer for SaigonBite OFDH Platform
Author: 522C0001 - Bui Vu Duy Khang (Team 10)
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class OrderLine:
    ItemID: int
    Quantity: int
    UnitPrice: float
    ItemName: str = ""
    Note: str = ""

    def LineTotal(self) -> float:
        return round(self.Quantity * self.UnitPrice, 2)


@dataclass
class Hub:
    HubID: Optional[int]
    Name: str
    Address: str
    District: str
    MaxCapacity: int
    Status: str = "Active"
    MaxDeliveryKm: float = 10.0

    def IsFull(self, activeOrders: int) -> bool:
        return activeOrders >= self.MaxCapacity

    def SetMaxCapacity(self, number: int) -> None:
        if number <= 0:
            raise ValueError("Max capacity must be a positive number.")
        self.MaxCapacity = number

    def Archive(self) -> None:
        self.Status = "Archived"


@dataclass
class Voucher:
    Code: str
    DiscountType: str  # 'Percent' or 'Fixed'
    DiscountValue: float
    ValidFrom: str
    ValidTo: str
    MinOrderAmount: float = 0.0

    def IsValid(self, subtotal: float) -> bool:
        today = datetime.now().strftime("%Y-%m-%d")
        return (self.ValidFrom <= today <= self.ValidTo) and (subtotal >= self.MinOrderAmount)

    def CalculateDiscount(self, subtotal: float) -> float:
        if not self.IsValid(subtotal):
            return 0.0
        if self.DiscountType == "Percent":
            return round(subtotal * (self.DiscountValue / 100.0), 2)
        return min(self.DiscountValue, subtotal)


@dataclass
class Payment:
    Method: str  # 'Cash' or 'Online'
    Amount: float
    Status: str = "Pending"  # 'Pending', 'Approved', 'Declined'
    PaymentID: Optional[int] = None
    OrderID: Optional[int] = None
    PaidAt: Optional[str] = None
    Provider: Optional[str] = None
    GatewayRef: Optional[str] = None


@dataclass
class OrderStatusLog:
    OrderID: int
    FromStatus: str
    ToStatus: str
    Reason: str = ""
    ChangedAt: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    LogID: Optional[int] = None


@dataclass
class Order:
    CustomerID: int
    HubID: int
    AddressID: int
    OrderID: Optional[int] = None
    VoucherCode: Optional[str] = None
    OrderDateTime: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    Status: str = "Draft"
    Subtotal: float = 0.0
    DeliveryFee: float = 0.0
    DiscountAmount: float = 0.0
    Surcharge: float = 0.0
    TotalAmount: float = 0.0
    DistanceKm: float = 0.0
    Lines: List[OrderLine] = field(default_factory=list)
    PaymentObj: Optional[Payment] = None

    def CalculateTotal(self, base_rate: float = 10000.0, rate_per_km: float = 5000.0) -> float:
        # Assumption A-01: Delivery fee = Base rate + (Distance * Rate/km)
        self.Subtotal = sum(line.LineTotal() for line in self.Lines)
        self.DeliveryFee = round(base_rate + (self.DistanceKm * rate_per_km), 2)
        self.TotalAmount = max(0.0, round(self.Subtotal + self.DeliveryFee + self.Surcharge - self.DiscountAmount, 2))
        return self.TotalAmount

    def ChangeStateToPendingHubConfirmation(self) -> None:
        if self.Status != "Draft":
            raise ValueError(f"Order #{self.OrderID} is '{self.Status}' and cannot move to Pending Hub Confirmation.")
        self.Status = "Pending Hub Confirmation"

    def ChangeStateToPreparing(self) -> None:
        if self.Status != "Pending Hub Confirmation":
            raise ValueError(f"Order #{self.OrderID} is '{self.Status}', not waiting for hub confirmation.")
        self.Status = "Preparing"

    def ChangeStateToReady(self) -> None:
        if self.Status != "Preparing":
            raise ValueError(f"Order #{self.OrderID} is '{self.Status}'; it must be Preparing before marking Ready.")
        self.Status = "Ready"

    def ChangeStateToRejected(self, reason: str) -> None:
        if self.Status != "Pending Hub Confirmation":
            raise ValueError(f"Order #{self.OrderID} is '{self.Status}' and cannot be rejected.")
        self.Status = "Rejected"


@dataclass
class Delivery:
    DeliveryID: int
    OrderID: int
    ShipperName: str
    PickupTime: str
    DeliveredTime: str
    Result: str
    FailureReason: str = ""

    def DurationMinutes(self) -> float:
        fmt = "%Y-%m-%d %H:%M:%S"
        start = datetime.strptime(self.PickupTime, fmt)
        end = datetime.strptime(self.DeliveredTime, fmt)
        return round((end - start).total_seconds() / 60.0, 2)


@dataclass
class Report:
    ReportType: str
    StartDate: str
    EndDate: str
    TotalSales: float = 0.0
    OrderCount: int = 0
    HubWorkloadSummary: str = ""
    AvgDeliveryMinutes: float = 0.0
    ExtraMetrics: dict = field(default_factory=dict)
    Rows: list = field(default_factory=list)

    def SetFigures(self, totalSales: float, orderCount: int, workload: str, avgMinutes: float) -> None:
        self.TotalSales = round(totalSales, 2)
        self.OrderCount = orderCount
        self.HubWorkloadSummary = workload
        self.AvgDeliveryMinutes = round(avgMinutes, 2)

    def IsEmpty(self) -> bool:
        return self.OrderCount == 0 and len(self.Rows) == 0