"""
Controller Layer for SaigonBite OFDH Platform (UC1 - UC4)
Author: 522C0001 - Bui Vu Duy Khang (Team 10)
"""
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from dao.daos import DeliveryDAO, HubDAO, OrderDAO, VoucherDAO
from domain.models import Hub, Order, OrderLine, OrderStatusLog, Payment, Report
from controllers.services import NotificationService, PaymentGatewayClient


class OrderController:
    def __init__(self, notification_service: NotificationService) -> None:
        self.order_dao = OrderDAO()
        self.hub_dao = HubDAO()
        self.voucher_dao = VoucherDAO()
        self.payment_client = PaymentGatewayClient()
        self.notification_service = notification_service

    def GetActiveHubs(self) -> List[Hub]:
        return [h for h in self.hub_dao.GetAllHubs() if h.Status != "Archived"]

    def GetHub(self, hubID: int) -> Optional[Hub]:
        return self.hub_dao.GetHub(hubID)

    def GetMenu(self, hubID: int) -> List[Dict]:
        return self.hub_dao.GetAvailableMenu(hubID)

    def GetAddresses(self, customerID: int) -> List[Dict]:
        return self.hub_dao.GetAddresses(customerID)

    def GetActiveOrderCount(self, hubID: int) -> int:
        return self.hub_dao.CountActiveOrders(hubID)

    def CheckHubCapacity(self, hubID: int) -> Tuple[bool, str, List[Hub]]:
        hub = self.hub_dao.GetHub(hubID)
        if not hub or hub.Status == "Archived":
            alts = self._get_alternative_hubs(hubID)
            alt_names = ", ".join(h.Name for h in alts) if alts else "No other hubs available"
            return False, f"Selected hub is archived or unavailable. Please choose another hub: {alt_names}.", alts

        active_count = self.hub_dao.CountActiveOrders(hubID)
        if hub.IsFull(active_count):
            alts = self._get_alternative_hubs(hubID)
            alt_names = ", ".join(h.Name for h in alts) if alts else "No other hubs available"
            return False, f"Selected hub is at max capacity. Please choose another hub: {alt_names}.", alts

        return True, "", []

    def _get_alternative_hubs(self, exclude_hub_id: int) -> List[Hub]:
        alternatives = []
        for h in self.hub_dao.GetAllHubs():
            if h.HubID != exclude_hub_id and h.Status == "Active":
                if not h.IsFull(self.hub_dao.CountActiveOrders(h.HubID)):
                    alternatives.append(h)
        return alternatives

    def ApplyVoucher(self, order: Order, code: str) -> Tuple[bool, str]:
        if not code or not code.strip():
            return True, ""
        voucher = self.voucher_dao.FindByCode(code)
        if not voucher:
            return False, f"Voucher '{code}' does not exist."
        if not voucher.IsValid(order.Subtotal):
            return False, f"Voucher '{code}' is expired or requires a minimum order of {voucher.MinOrderAmount:,.0f} VND."
        order.VoucherCode = voucher.Code
        order.DiscountAmount = voucher.CalculateDiscount(order.Subtotal)
        return True, f"Voucher '{voucher.Code}' applied (-{order.DiscountAmount:,.0f} VND)."

    def VerifyPayment(self, amount: float, token: str) -> bool:
        return self.payment_client.Authorize(amount, token)

    def PreviewOrder(
        self,
        customerID: int,
        hubID: int,
        addressID: int,
        cart: List[OrderLine],
        voucherCode: str,
    ) -> Tuple[bool, str, Optional[Order]]:
        if not cart:
            return False, "Your cart is empty. Please add at least one item.", None

        has_capacity, cap_msg, _ = self.CheckHubCapacity(hubID)
        if not has_capacity:
            return False, cap_msg, None

        addresses = self.hub_dao.GetAddresses(customerID)
        addr = next((a for a in addresses if a["addressID"] == addressID), None)
        distance_km = addr["distanceKm"] if addr else 3.0

        hub = self.hub_dao.GetHub(hubID)
        if hub and distance_km > hub.MaxDeliveryKm:
            return (
                False,
                f"Address is {distance_km} km away. {hub.Name} delivers up to {hub.MaxDeliveryKm} km. Please choose another hub or address.",
                None,
            )

        order = Order(
            CustomerID=customerID,
            HubID=hubID,
            AddressID=addressID,
            DistanceKm=distance_km,
            Lines=cart,
        )
        order.CalculateTotal()

        voucher_msg = ""
        if voucherCode and voucherCode.strip():
            v_ok, voucher_msg = self.ApplyVoucher(order, voucherCode)
            if not v_ok:
                return False, voucher_msg, None
            order.CalculateTotal()

        return True, voucher_msg, order

    def SubmitOrder(
        self,
        customerID: int,
        hubID: int,
        addressID: int,
        cart: List[OrderLine],
        voucherCode: str,
        method: str,
        paymentToken: str = "MOCK-OK",
    ) -> Tuple[bool, str, Optional[int]]:
        ok, voucher_msg, order = self.PreviewOrder(customerID, hubID, addressID, cart, voucherCode)
        if not ok or order is None:
            return False, voucher_msg, None

        if method == "Online":
            approved = self.VerifyPayment(order.TotalAmount, paymentToken)
            if not approved:
                return False, "Online payment declined. Please retry or switch to Cash on Delivery.", None
            order.PaymentObj = Payment(
                Method="Online",
                Amount=order.TotalAmount,
                Status="Approved",
                PaidAt=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                Provider="MockPay",
                GatewayRef=f"TXN-{int(datetime.now().timestamp())}",
            )
        else:
            order.PaymentObj = Payment(Method="Cash", Amount=order.TotalAmount, Status="Pending")

        try:
            order.ChangeStateToPendingHubConfirmation()
        except ValueError as e:
            return False, str(e), None

        order_id = self.order_dao.InsertOrder(order)
        self.order_dao.InsertStatusLog(
            OrderStatusLog(
                OrderID=order_id,
                FromStatus="Draft",
                ToStatus="Pending Hub Confirmation",
                Reason="Order submitted by customer",
            )
        )
        success_msg = f"Order #{order_id} confirmed! Total: {order.TotalAmount:,.0f} VND. {voucher_msg}".strip()
        return True, success_msg, order_id

    def GetPendingOrders(self, hubID: int) -> List[Order]:
        return self.order_dao.GetOrdersByHubAndStatus(hubID, ["Pending Hub Confirmation", "Preparing"])

    def UpdateOrderStatus(self, orderID: int, newStatus: str) -> Tuple[bool, str]:
        order = self.order_dao.GetOrderByID(orderID)
        if not order:
            return False, f"Order #{orderID} not found."

        old_status = order.Status
        try:
            if newStatus == "Preparing":
                order.ChangeStateToPreparing()
            elif newStatus == "Ready":
                order.ChangeStateToReady()
            else:
                return False, f"Invalid target status: {newStatus}"
        except ValueError as e:
            return False, str(e)

        self.order_dao.UpdateStatusInDB(orderID, order.Status)
        self.order_dao.InsertStatusLog(
            OrderStatusLog(OrderID=orderID, FromStatus=old_status, ToStatus=order.Status, Reason="Kitchen update")
        )

        if order.Status == "Ready":
            hub = self.hub_dao.GetHub(order.HubID)
            hub_addr = hub.Address if hub else f"Hub #{order.HubID}"
            alert = self.notification_service.NotifyShipper(orderID, hub_addr)
            return True, f"Order #{orderID} marked Ready. {alert}"

        return True, f"Order #{orderID} is now Preparing."

    def RejectOrder(self, orderID: int, reason: str) -> Tuple[bool, str]:
        order = self.order_dao.GetOrderByID(orderID)
        if not order:
            return False, f"Order #{orderID} not found."
        if not reason or not reason.strip():
            return False, "Please provide a reason for rejecting the order."

        old_status = order.Status
        try:
            order.ChangeStateToRejected(reason.strip())
        except ValueError as e:
            return False, str(e)

        self.order_dao.UpdateStatusInDB(orderID, order.Status)
        self.order_dao.InsertStatusLog(
            OrderStatusLog(OrderID=orderID, FromStatus=old_status, ToStatus="Rejected", Reason=reason.strip())
        )
        alert = self.notification_service.NotifyCustomer(orderID, f"Rejected ({reason.strip()}). Please modify your order.")
        return True, f"Order #{orderID} rejected. {alert}"


class HubController:
    def __init__(self) -> None:
        self.hub_dao = HubDAO()

    def ListHubs(self) -> List[Dict]:
        hubs = self.hub_dao.GetAllHubs()
        result = []
        for h in hubs:
            active_orders = self.hub_dao.CountActiveOrders(h.HubID)
            result.append({
                "hub": h,
                "activeOrders": active_orders,
                "isFull": h.IsFull(active_orders),
            })
        return result

    def ValidateCapacityNumber(self, input_str: str) -> Tuple[bool, int]:
        try:
            val = int(input_str)
            return (0 < val <= 1000), val
        except (ValueError, TypeError):
            return False, 0

    def CreateHub(self, name: str, address: str, district: str, input_str: str) -> Tuple[bool, str]:
        valid, capacity = self.ValidateCapacityNumber(input_str)
        if not valid:
            return False, "Capacity must be a positive integer between 1 and 1000."
        if not name.strip() or not address.strip() or not district.strip():
            return False, "Hub name, address, and district are required."

        hub = Hub(HubID=None, Name=name.strip(), Address=address.strip(), District=district.strip(), MaxCapacity=capacity)
        hub_id = self.hub_dao.InsertHub(hub)
        return True, f"Hub '{hub.Name}' (#{hub_id}) created with max capacity {capacity}."

    def UpdateCapacity(self, hubID: int, input_str: str) -> Tuple[bool, str]:
        valid, capacity = self.ValidateCapacityNumber(input_str)
        if not valid:
            return False, "Capacity must be a positive integer between 1 and 1000."
        hub = self.hub_dao.GetHub(hubID)
        if not hub:
            return False, f"Hub #{hubID} not found."

        hub.SetMaxCapacity(capacity)
        self.hub_dao.UpdateCapacity(hubID, capacity)
        return True, f"Updated '{hub.Name}' max capacity to {capacity}."

    def ArchiveHub(self, hubID: int) -> Tuple[bool, str]:
        hub = self.hub_dao.GetHub(hubID)
        if not hub:
            return False, f"Hub #{hubID} not found."
        if self.hub_dao.CountActiveOrders(hubID) > 0:
            return False, f"Hub '{hub.Name}' still has active orders. Finish or reject them first."
        hub.Archive()
        self.hub_dao.ArchiveHub(hubID)
        return True, f"Hub '{hub.Name}' has been archived."


class ReportController:
    def __init__(self) -> None:
        self.order_dao = OrderDAO()
        self.hub_dao = HubDAO()
        self.delivery_dao = DeliveryDAO()
    def ValidateDateRange(self, startDate: str, endDate: str) -> bool:
        if not startDate or not endDate:
            return False
        return startDate <= endDate

    def GenerateSalesData(self, orders: List[Order]) -> Tuple[float, dict, list]:
        hub_names = {h.HubID: h.Name for h in self.hub_dao.GetAllHubs()}
        valid_orders = [o for o in orders if o.Status != "Rejected"]
        total_sales = sum(o.TotalAmount for o in valid_orders)
        total_discounts = sum(o.DiscountAmount for o in valid_orders)
        avg_order_value = round(total_sales / len(valid_orders), 2) if valid_orders else 0.0

        metrics = {
            "totalDiscounts": round(total_discounts, 2),
            "avgOrderValue": avg_order_value,
            "validOrders": len(valid_orders),
        }
        rows = [
            {
                "orderID": o.OrderID,
                "date": o.OrderDateTime,
                "hubName": hub_names.get(o.HubID, f"Hub #{o.HubID}"),
                "status": o.Status,
                "subtotal": o.Subtotal,
                "deliveryFee": o.DeliveryFee,
                "discount": o.DiscountAmount,
                "total": o.TotalAmount,
            }
            for o in orders
        ]
        return total_sales, metrics, rows

    def GenerateHubWorkload(self, orders: List[Order]) -> Tuple[str, dict, list]:
        hubs = self.hub_dao.GetAllHubs()
        counts: Dict[int, int] = {h.HubID: 0 for h in hubs}
        rejected_counts: Dict[int, int] = {h.HubID: 0 for h in hubs}

        for o in orders:
            counts[o.HubID] = counts.get(o.HubID, 0) + 1
            if o.Status == "Rejected":
                rejected_counts[o.HubID] = rejected_counts.get(o.HubID, 0) + 1

        rows = []
        for h in hubs:
            active_now = self.hub_dao.CountActiveOrders(h.HubID)
            utilization = round((active_now / h.MaxCapacity) * 100, 1) if h.MaxCapacity > 0 else 0.0
            rows.append({
                "hubID": h.HubID,
                "hubName": h.Name,
                "district": h.District,
                "ordersInRange": counts.get(h.HubID, 0),
                "rejectedCount": rejected_counts.get(h.HubID, 0),
                "activeLoad": f"{active_now} / {h.MaxCapacity}",
                "utilization": utilization,
                "status": h.Status,
            })

        busiest = max(rows, key=lambda r: r["ordersInRange"]) if rows else None
        busiest_label = f"{busiest['hubName']} ({busiest['ordersInRange']} orders)" if busiest and busiest["ordersInRange"] > 0 else "N/A"
        total_rejected = sum(rejected_counts.values())

        summary = " | ".join(f"{r['hubName']}: {r['ordersInRange']} orders" for r in rows if r["ordersInRange"] > 0) or "No hub activity"
        metrics = {
            "busiestHub": busiest_label,
            "totalRejected": total_rejected,
            "activeHubs": sum(1 for h in hubs if h.Status != "Archived"),
        }
        return summary, metrics, rows

    def GenerateDeliveryPerformance(self, startDate: str, endDate: str) -> Tuple[float, dict, list]:
        deliveries = self.delivery_dao.GetDeliveriesByDate(startDate, endDate)
        delivered = [d for d in deliveries if d.Result == "Delivered"]
        failed = [d for d in deliveries if d.Result == "Failed"]

        durations = [d.DurationMinutes() for d in delivered]
        avg_minutes = round(sum(durations) / len(durations), 2) if durations else 0.0
        success_rate = round((len(delivered) / len(deliveries)) * 100, 1) if deliveries else 0.0

        metrics = {
            "totalDeliveries": len(deliveries),
            "deliveredCount": len(delivered),
            "failedCount": len(failed),
            "successRate": success_rate,
        }
        rows = [
            {
                "deliveryID": d.DeliveryID,
                "orderID": d.OrderID,
                "shipperName": d.ShipperName,
                "pickupTime": d.PickupTime,
                "deliveredTime": d.DeliveredTime,
                "duration": d.DurationMinutes(),
                "result": d.Result,
                "failureReason": d.FailureReason or "—",
            }
            for d in deliveries
        ]
        return avg_minutes, metrics, rows

    def GenerateReport(self, reportType: str, startDate: str, endDate: str) -> Tuple[bool, str, Optional[Report]]:
        if not self.ValidateDateRange(startDate, endDate):
            return False, "Invalid date range: End date must be on or after Start date.", None

        orders = self.order_dao.GetOrdersByDate(startDate, endDate)
        report = Report(ReportType=reportType, StartDate=startDate, EndDate=endDate)

        if reportType == "Sales":
            if not orders:
                return True, "No orders found in the selected date range.", report
            total_sales, metrics, rows = self.GenerateSalesData(orders)
            report.SetFigures(total_sales, len(orders), "", 0.0)
            report.ExtraMetrics = metrics
            report.Rows = rows

        elif reportType == "Hub Workload":
            if not orders:
                return True, "No hub activity found in the selected date range.", report
            workload, metrics, rows = self.GenerateHubWorkload(orders)
            report.SetFigures(0.0, len(orders), workload, 0.0)
            report.ExtraMetrics = metrics
            report.Rows = rows

        elif reportType == "Delivery Performance":
            avg_minutes, metrics, rows = self.GenerateDeliveryPerformance(startDate, endDate)
            if not rows:
                return True, "No delivery records found in the selected date range.", report
            report.SetFigures(0.0, metrics["totalDeliveries"], "", avg_minutes)
            report.ExtraMetrics = metrics
            report.Rows = rows

        else:
            return False, f"Unknown report type: {reportType}", None

        return True, f"{reportType} report generated successfully.", report