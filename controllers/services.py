"""
External & Supporting Services (Controller Layer) for SaigonBite OFDH
Author: 522C0001 - Bui Vu Duy Khang (Team 10)
"""
from datetime import datetime
from typing import List, Dict


class PaymentGatewayClient:
    def Authorize(self, amount: float, token: str) -> bool:
        # Simulate a declined card if the user enters 'DECLINE' as the mock token
        if token and token.strip().upper() == "DECLINE":
            return False
        return amount >= 0


class NotificationService:
    def __init__(self) -> None:
        self.logs: List[Dict[str, str]] = []

    def NotifyShipper(self, orderID: int, hubAddress: str) -> str:
        msg = f"[SHIPPER ALERT] Order #{orderID} is READY for pickup at {hubAddress}."
        self.logs.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "message": msg})
        return msg

    def NotifyCustomer(self, orderID: int, message: str) -> str:
        msg = f"[CUSTOMER ALERT] Order #{orderID} update: {message}"
        self.logs.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "message": msg})
        return msg