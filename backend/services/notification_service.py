from urllib.parse import quote


STATUS_MESSAGES = {
    "Confirmed": "Your SugarBliss order {code} (₹{total:,}) has been confirmed! We are preparing your sweets fresh.",
    "Preparing": "Good news! Our kitchen has started preparing your SugarBliss order {code}.",
    "Dispatched": "Your SugarBliss order {code} is out for delivery to {address}. Please keep ₹{total:,} ready ({method}).",
    "Delivered": "Your SugarBliss order {code} has been delivered. Thank you for ordering from SugarBliss, Bhimavaram!",
    "Cancelled": "Your SugarBliss order {code} has been cancelled. Contact us on WhatsApp if you have any questions.",
}


def build_customer_whatsapp_url(order) -> str:
    phone = "".join(ch for ch in (order.customer_phone or "") if ch.isdigit())
    if len(phone) == 10:
        phone = "91" + phone

    payment_method = order.payments[0].method if order.payments else "COD"
    template = STATUS_MESSAGES.get(
        order.status,
        "Update on your SugarBliss order {code}: status is now {status}.",
    )
    msg = template.format(
        code=order.order_code,
        total=order.total_paise // 100,
        address=order.delivery_address,
        method=payment_method,
        status=order.status,
    )
    return f"https://wa.me/{phone}?text={quote(msg)}"