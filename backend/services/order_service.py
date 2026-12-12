import random
import re
from datetime import datetime, timezone
from backend.extensions import db
from backend.models import Order, OrderItem, Payment, Product, StoreSetting

PROMOS = {
    "SWEET20": {"type": "pct", "value": 20},
    "FREESHIP": {"type": "ship"},
}
ALLOWED_PAYMENT_METHODS = {"COD", "UPI"}


class OrderValidationError(Exception):
    pass


def _generate_order_code() -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d")
    rand = random.randint(1000, 9999)
    return f"SB-{stamp}-{rand}"


def place_customer_order(user, payload: dict) -> Order:
    name = str(payload.get("name", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    addr = str(payload.get("addr", "")).strip()
    city = str(payload.get("city", "")).strip()
    pin = str(payload.get("pin", "")).strip()
    promo_code = str(payload.get("promo", "")).strip().upper()
    payment_method = str(payload.get("payment_method", "COD")).strip().upper()
    raw_items = payload.get("items", [])

    if len(name) < 2:
        raise OrderValidationError("Please enter your full name.")
    if not re.fullmatch(r"[6-9]\d{9}", phone):
        raise OrderValidationError("Please enter a valid 10-digit Indian mobile number.")
    if len(addr) < 5 or not city:
        raise OrderValidationError("Please enter a complete delivery address and city.")
    if not re.fullmatch(r"\d{6}", pin):
        raise OrderValidationError("Please enter a valid 6-digit PIN code.")
    if payment_method not in ALLOWED_PAYMENT_METHODS:
        raise OrderValidationError("Invalid payment method selected.")
    if not isinstance(raw_items, list) or not raw_items:
        raise OrderValidationError("Your cart is empty.")

    settings = StoreSetting.get_settings()
    if payment_method == "UPI" and not settings.upi_enabled:
        raise OrderValidationError("UPI on delivery is currently disabled.")

    requested = {}
    for entry in raw_items:
        try:
            pid = int(entry.get("product_id"))
            qty = int(entry.get("quantity"))
        except (TypeError, ValueError):
            raise OrderValidationError("Invalid cart item data.")
        if qty <= 0:
            raise OrderValidationError("Item quantities must be at least 1.")
        requested[pid] = requested.get(pid, 0) + qty

    try:
        products = (
            Product.query.filter(
                Product.id.in_(requested.keys()), Product.is_active.is_(True)
            )
            .with_for_update()
            .all()
        )
        product_map = {p.id: p for p in products}

        subtotal_paise = 0
        order_items = []

        for pid, qty in requested.items():
            product = product_map.get(pid)
            if not product:
                raise OrderValidationError("One or more items are no longer available.")
            if product.stock < qty:
                raise OrderValidationError(
                    f"Only {product.stock} left for {product.name}. Please update your cart."
                )

            line_total = product.price_paise * qty
            subtotal_paise += line_total
            product.stock -= qty

            order_items.append(
                OrderItem(
                    product_id=product.id,
                    product_name=product.name,
                    quantity=qty,
                    unit_price_paise=product.price_paise,
                    line_total_paise=line_total,
                )
            )

        discount_paise = 0
        free_ship = False
        promo = PROMOS.get(promo_code)
        if promo:
            if promo["type"] == "pct":
                discount_paise = (subtotal_paise * promo["value"]) // 100
            elif promo["type"] == "ship":
                free_ship = True
        else:
            promo_code = ""

        after_discount = max(0, subtotal_paise - discount_paise)
        delivery_paise = (
            0
            if (free_ship or after_discount >= settings.free_delivery_paise)
            else settings.delivery_fee_paise
        )
        total_paise = after_discount + delivery_paise

        order = Order(
            order_code=_generate_order_code(),
            user_id=user.id,
            customer_name=name,
            customer_phone=phone,
            delivery_address=f"{addr}, {city} - {pin}",
            promo_code=promo_code,
            subtotal_paise=subtotal_paise,
            discount_paise=discount_paise,
            delivery_paise=delivery_paise,
            total_paise=total_paise,
            status="Placed",
            items=order_items,
        )
        db.session.add(order)
        db.session.flush()

        payment = Payment(order_id=order.id, method=payment_method, status="Pending")
        db.session.add(payment)

        db.session.commit()
        return order
    except OrderValidationError:
        db.session.rollback()
        raise
    except Exception:
        db.session.rollback()
        raise OrderValidationError("Could not place your order right now. Please try again.")