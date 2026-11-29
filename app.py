"""
Main Flask Application (View Layer Routing) for SaigonBite OFDH Platform
Author: 522C0001 - Bui Vu Duy Khang (Team 10)
"""
from flask import Flask, flash, redirect, render_template, request, url_for
from dao.database import init_db
from domain.models import OrderLine
from controllers.services import NotificationService
from controllers.controllers import HubController, OrderController, ReportController

app = Flask(__name__)
app.secret_key = "saigonbite-ofdh-team10-secret"

init_db()

notification_service = NotificationService()
order_controller = OrderController(notification_service)
hub_controller = HubController()
report_controller = ReportController()


def parse_qty(raw_value: str) -> int:
    try:
        return max(0, int(float(raw_value or 0)))
    except (ValueError, TypeError):
        return 0


@app.route("/")
def index():
    return redirect(url_for("customer_ui"))

@app.route("/customer", methods=["GET", "POST"])
def customer_ui():
    hubs = order_controller.GetActiveHubs()
    selected_hub_id = int(request.values.get("hubID", hubs[0].HubID if hubs else 1))
    menu = order_controller.GetMenu(selected_hub_id)
    addresses = order_controller.GetAddresses(1)

    if request.method == "POST":
        address_id = int(request.form.get("addressID", 1))
        voucher_code = request.form.get("voucherCode", "").strip()
        method = request.form.get("paymentMethod", "Cash")
        payment_token = request.form.get("paymentToken", "MOCK-OK")

        cart = []
        for item in menu:
            qty = parse_qty(request.form.get(f"qty_{item['itemID']}"))
            if qty > 0:
                cart.append(
                    OrderLine(
                        ItemID=item["itemID"],
                        Quantity=qty,
                        UnitPrice=item["price"],
                        ItemName=item["nameEn"],
                    )
                )

        ok, msg, preview_order = order_controller.PreviewOrder(
            customerID=1,
            hubID=selected_hub_id,
            addressID=address_id,
            cart=cart,
            voucherCode=voucher_code,
        )
        if not ok:
            flash(msg, "danger")
            return redirect(url_for("customer_ui", hubID=selected_hub_id))

        selected_hub = order_controller.GetHub(selected_hub_id)
        addr = next((a for a in addresses if a["addressID"] == address_id), None)
        return render_template(
            "price_summary.html",
            order=preview_order,
            hub=selected_hub,
            address=addr,
            voucher_code=voucher_code,
            voucher_msg=msg,
            payment_method=method,
            payment_token=payment_token,
        )

    active_count = order_controller.GetActiveOrderCount(selected_hub_id)
    selected_hub = order_controller.GetHub(selected_hub_id)
    return render_template(
        "customer.html",
        hubs=hubs,
        selected_hub=selected_hub,
        active_count=active_count,
        menu=menu,
        addresses=addresses,
    )


@app.route("/customer/confirm", methods=["POST"])
def customer_confirm():
    selected_hub_id = int(request.form.get("hubID", 1))
    address_id = int(request.form.get("addressID", 1))
    voucher_code = request.form.get("voucherCode", "").strip()
    method = request.form.get("paymentMethod", "Cash")
    payment_token = request.form.get("paymentToken", "MOCK-OK")

    menu = order_controller.GetMenu(selected_hub_id)
    cart = []
    for item in menu:
        qty = parse_qty(request.form.get(f"qty_{item['itemID']}"))
        if qty > 0:
            cart.append(
                OrderLine(
                    ItemID=item["itemID"],
                    Quantity=qty,
                    UnitPrice=item["price"],
                    ItemName=item["nameEn"],
                )
            )

    ok, msg, _ = order_controller.SubmitOrder(
        customerID=1,
        hubID=selected_hub_id,
        addressID=address_id,
        cart=cart,
        voucherCode=voucher_code,
        method=method,
        paymentToken=payment_token,
    )
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("customer_ui", hubID=selected_hub_id))

@app.route("/kitchen", methods=["GET", "POST"])
def kitchen_ui():
    hubs = order_controller.GetActiveHubs()
    selected_hub_id = int(request.values.get("hubID", hubs[0].HubID if hubs else 1))

    if request.method == "POST":
        action = request.form.get("action")
        order_id = int(request.form.get("orderID"))
        if action == "confirm":
            ok, msg = order_controller.UpdateOrderStatus(order_id, "Preparing")
        elif action == "ready":
            ok, msg = order_controller.UpdateOrderStatus(order_id, "Ready")
        elif action == "reject":
            reason = request.form.get("reason", "")
            ok, msg = order_controller.RejectOrder(order_id, reason)
        else:
            ok, msg = False, "Unknown action."
        flash(msg, "success" if ok else "danger")
        return redirect(url_for("kitchen_ui", hubID=selected_hub_id))

    orders = order_controller.GetPendingOrders(selected_hub_id)
    return render_template(
        "kitchen.html",
        hubs=hubs,
        selected_hub_id=selected_hub_id,
        orders=orders,
        notifications=notification_service.logs[:5],
    )

@app.route("/admin", methods=["GET", "POST"])
def admin_ui():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "create":
            ok, msg = hub_controller.CreateHub(
                request.form.get("name", ""),
                request.form.get("address", ""),
                request.form.get("district", ""),
                request.form.get("maxCapacity", ""),
            )
        elif action == "update_capacity":
            ok, msg = hub_controller.UpdateCapacity(
                int(request.form.get("hubID")),
                request.form.get("maxCapacity", ""),
            )
        elif action == "archive":
            ok, msg = hub_controller.ArchiveHub(int(request.form.get("hubID")))
        else:
            ok, msg = False, "Unknown action."
        flash(msg, "success" if ok else "danger")
        return redirect(url_for("admin_ui"))

    hub_rows = hub_controller.ListHubs()
    return render_template("admin.html", hub_rows=hub_rows)

@app.route("/manager", methods=["GET", "POST"])
def manager_ui():
    report = None
    report_type = request.form.get("reportType", "Sales")
    start_date = request.form.get("startDate", "2026-11-01")
    end_date = request.form.get("endDate", "2026-11-30")

    if request.method == "POST":
        ok, msg, report = report_controller.GenerateReport(report_type, start_date, end_date)
        flash(msg, "success" if ok else "danger")

    return render_template(
        "manager.html",
        report=report,
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
    )


if __name__ == "__main__":
    app.run(debug=True)