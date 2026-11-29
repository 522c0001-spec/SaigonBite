"""
Data Access Layer (DAOs) for SaigonBite OFDH Platform
Author: 522C0001 - Bui Vu Duy Khang (Team 10)
"""
from typing import Dict, List, Optional
from dao.database import get_connection
from domain.models import Delivery, Hub, Order, OrderLine, OrderStatusLog, Voucher


class HubDAO:
    def InsertHub(self, hub: Hub) -> int:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO Hub (name, address, district, maxCapacity, maxDeliveryKm, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (hub.Name, hub.Address, hub.District, hub.MaxCapacity, hub.MaxDeliveryKm, hub.Status),
        )
        hub_id = cur.lastrowid
        cur.execute(
            """
            INSERT INTO HubMenuItem (hubID, itemID, isAvailable)
            SELECT ?, itemID, 1 FROM MenuItem
            """,
            (hub_id,),
        )
        conn.commit()
        conn.close()
        return hub_id

    def GetAllHubs(self) -> List[Hub]:
        conn = get_connection()
        rows = conn.execute("SELECT * FROM Hub ORDER BY hubID ASC").fetchall()
        conn.close()
        return [
            Hub(
                HubID=r["hubID"],
                Name=r["name"],
                Address=r["address"],
                District=r["district"],
                MaxCapacity=r["maxCapacity"],
                Status=r["status"],
                MaxDeliveryKm=r["maxDeliveryKm"],
            )
            for r in rows
        ]

    def GetHub(self, hubID: int) -> Optional[Hub]:
        conn = get_connection()
        r = conn.execute("SELECT * FROM Hub WHERE hubID = ?", (hubID,)).fetchone()
        conn.close()
        if not r:
            return None
        return Hub(
            HubID=r["hubID"],
            Name=r["name"],
            Address=r["address"],
            District=r["district"],
            MaxCapacity=r["maxCapacity"],
            Status=r["status"],
            MaxDeliveryKm=r["maxDeliveryKm"],
        )

    def CountActiveOrders(self, hubID: int) -> int:
        # Assumption A-02: Active orders = 'Pending Hub Confirmation' or 'Preparing'
        conn = get_connection()
        row = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM Orders
            WHERE hubID = ? AND status IN ('Pending Hub Confirmation', 'Preparing')
            """,
            (hubID,),
        ).fetchone()
        conn.close()
        return row["cnt"] if row else 0

    def UpdateCapacity(self, hubID: int, capacity: int) -> None:
        conn = get_connection()
        conn.execute("UPDATE Hub SET maxCapacity = ? WHERE hubID = ?", (capacity, hubID))
        conn.commit()
        conn.close()

    def ArchiveHub(self, hubID: int) -> None:
        conn = get_connection()
        conn.execute("UPDATE Hub SET status = 'Archived' WHERE hubID = ?", (hubID,))
        conn.commit()
        conn.close()

    def GetAvailableMenu(self, hubID: int) -> List[Dict]:
        conn = get_connection()
        rows = conn.execute(
            """
            SELECT m.itemID, m.brandName, m.nameVi, m.nameEn, m.price
            FROM MenuItem m
            JOIN HubMenuItem hm ON m.itemID = hm.itemID
            WHERE hm.hubID = ? AND hm.isAvailable = 1
            ORDER BY m.itemID ASC
            """,
            (hubID,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def GetAddresses(self, customerID: int = 1) -> List[Dict]:
        conn = get_connection()
        rows = conn.execute(
            "SELECT * FROM Address WHERE customerID = ? ORDER BY addressID ASC", (customerID,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]


class VoucherDAO:
    def FindByCode(self, code: str) -> Optional[Voucher]:
        if not code:
            return None
        conn = get_connection()
        r = conn.execute("SELECT * FROM Voucher WHERE UPPER(code) = UPPER(?)", (code.strip(),)).fetchone()
        conn.close()
        if not r:
            return None
        return Voucher(
            Code=r["code"],
            DiscountType=r["discountType"],
            DiscountValue=r["discountValue"],
            ValidFrom=r["validFrom"],
            ValidTo=r["validTo"],
            MinOrderAmount=r["minOrderAmount"],
        )


class OrderDAO:
    def InsertOrder(self, order: Order) -> int:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO Orders (
                customerID, hubID, addressID, voucherCode, orderDateTime,
                status, subtotal, deliveryFee, discountAmount, surcharge, totalAmount, distanceKm
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order.CustomerID,
                order.HubID,
                order.AddressID,
                order.VoucherCode,
                order.OrderDateTime,
                order.Status,
                order.Subtotal,
                order.DeliveryFee,
                order.DiscountAmount,
                order.Surcharge,
                order.TotalAmount,
                order.DistanceKm,
            ),
        )
        order_id = cur.lastrowid

        for line in order.Lines:
            cur.execute(
                """
                INSERT INTO OrderLine (orderID, itemID, quantity, unitPrice, note)
                VALUES (?, ?, ?, ?, ?)
                """,
                (order_id, line.ItemID, line.Quantity, line.UnitPrice, line.Note),
            )

        if order.PaymentObj:
            cur.execute(
                """
                INSERT INTO Payment (orderID, method, amount, status, paidAt, provider, gatewayRef)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    order.PaymentObj.Method,
                    order.PaymentObj.Amount,
                    order.PaymentObj.Status,
                    order.PaymentObj.PaidAt,
                    order.PaymentObj.Provider,
                    order.PaymentObj.GatewayRef,
                ),
            )

        conn.commit()
        conn.close()
        return order_id

    def GetOrderLines(self, orderID: int) -> List[OrderLine]:
        conn = get_connection()
        rows = conn.execute(
            """
            SELECT l.itemID, l.quantity, l.unitPrice, l.note, m.nameEn
            FROM OrderLine l
            JOIN MenuItem m ON m.itemID = l.itemID
            WHERE l.orderID = ?
            """,
            (orderID,),
        ).fetchall()
        conn.close()
        return [
            OrderLine(
                ItemID=r["itemID"],
                Quantity=r["quantity"],
                UnitPrice=r["unitPrice"],
                ItemName=r["nameEn"],
                Note=r["note"],
            )
            for r in rows
        ]

    def GetOrdersByHubAndStatus(self, hubID: int, statuses: List[str]) -> List[Order]:
        conn = get_connection()
        placeholders = ",".join("?" for _ in statuses)
        rows = conn.execute(
            f"SELECT * FROM Orders WHERE hubID = ? AND status IN ({placeholders}) ORDER BY orderID DESC",
            [hubID] + statuses,
        ).fetchall()
        conn.close()
        orders = [self._row_to_order(r) for r in rows]
        for o in orders:
            o.Lines = self.GetOrderLines(o.OrderID)
        return orders

    def GetOrderByID(self, orderID: int) -> Optional[Order]:
        conn = get_connection()
        r = conn.execute("SELECT * FROM Orders WHERE orderID = ?", (orderID,)).fetchone()
        conn.close()
        return self._row_to_order(r) if r else None

    def UpdateStatusInDB(self, orderID: int, status: str) -> None:
        conn = get_connection()
        conn.execute("UPDATE Orders SET status = ? WHERE orderID = ?", (status, orderID))
        conn.commit()
        conn.close()

    def InsertStatusLog(self, log: OrderStatusLog) -> int:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO OrderStatusLog (orderID, changedAt, fromStatus, toStatus, reason)
            VALUES (?, ?, ?, ?, ?)
            """,
            (log.OrderID, log.ChangedAt, log.FromStatus, log.ToStatus, log.Reason),
        )
        log_id = cur.lastrowid
        conn.commit()
        conn.close()
        return log_id

    def GetOrdersByDate(self, startDate: str, endDate: str) -> List[Order]:
        conn = get_connection()
        rows = conn.execute(
            """
            SELECT * FROM Orders
            WHERE DATE(orderDateTime) BETWEEN ? AND ?
            ORDER BY orderDateTime DESC
            """,
            (startDate, endDate),
        ).fetchall()
        conn.close()
        return [self._row_to_order(r) for r in rows]

    def _row_to_order(self, r) -> Order:
        return Order(
            OrderID=r["orderID"],
            CustomerID=r["customerID"],
            HubID=r["hubID"],
            AddressID=r["addressID"],
            VoucherCode=r["voucherCode"],
            OrderDateTime=r["orderDateTime"],
            Status=r["status"],
            Subtotal=r["subtotal"],
            DeliveryFee=r["deliveryFee"],
            DiscountAmount=r["discountAmount"],
            Surcharge=r["surcharge"],
            TotalAmount=r["totalAmount"],
            DistanceKm=r["distanceKm"],
        )


class DeliveryDAO:
    def GetDeliveriesByDate(self, startDate: str, endDate: str) -> List[Delivery]:
        conn = get_connection()
        rows = conn.execute(
            """
            SELECT * FROM Delivery
            WHERE DATE(pickupTime) BETWEEN ? AND ?
            ORDER BY deliveryID DESC
            """,
            (startDate, endDate),
        ).fetchall()
        conn.close()
        return [
            Delivery(
                DeliveryID=r["deliveryID"],
                OrderID=r["orderID"],
                ShipperName=r["shipperName"],
                PickupTime=r["pickupTime"],
                DeliveredTime=r["deliveredTime"],
                Result=r["result"],
                FailureReason=r["failureReason"],
            )
            for r in rows
        ]