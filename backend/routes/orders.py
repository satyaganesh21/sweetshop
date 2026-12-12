from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from backend.models import Order, Product
from backend.services.order_service import OrderValidationError, place_customer_order

orders_bp = Blueprint("orders", __name__, url_prefix="/api/orders")


@orders_bp.route("", methods=["GET"])
@login_required
def my_orders():
    orders = (
        Order.query.filter_by(user_id=current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return jsonify({"orders": [o.to_dict() for o in orders]}), 200


@orders_bp.route("", methods=["POST"])
def create_order():
    if not current_user.is_authenticated:
        return jsonify({"error": "Please sign in or register before placing an order."}), 401

    payload = request.get_json(silent=True) or {}
    try:
        order = place_customer_order(current_user, payload)
    except OrderValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    # Return updated stock counts so the storefront grid stays synced
    updated_products = [
        p.to_dict() for p in Product.query.filter_by(is_active=True).order_by(Product.id).all()
    ]
    return jsonify(
        {
            "message": "Order placed successfully.",
            "order": order.to_dict(),
            "products": updated_products,
        }
    ), 201