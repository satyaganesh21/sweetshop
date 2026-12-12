from datetime import datetime, timezone
from backend.extensions import db


class Order(db.Model):
    __tablename__ = "orders"

    id = db.Column(db.Integer, primary_key=True)
    order_code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    customer_phone = db.Column(db.String(15), nullable=False)
    delivery_address = db.Column(db.Text, nullable=False)
    promo_code = db.Column(db.String(30), default="", nullable=False)
    subtotal_paise = db.Column(db.Integer, nullable=False)
    discount_paise = db.Column(db.Integer, default=0, nullable=False)
    delivery_paise = db.Column(db.Integer, default=0, nullable=False)
    total_paise = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(30), default="Placed", nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    user = db.relationship("User", back_populates="orders")
    items = db.relationship(
        "OrderItem", back_populates="order", cascade="all, delete-orphan", lazy=True
    )
    payments = db.relationship(
        "Payment", back_populates="order", cascade="all, delete-orphan", lazy=True
    )

    def to_dict(self):
        latest_payment = self.payments[-1] if self.payments else None
        return {
            "id": self.order_code,
            "db_id": self.id,
            "status": self.status,
            "payment_method": latest_payment.method if latest_payment else "COD",
            "payment_status": latest_payment.status if latest_payment else "Pending",
            "date": self.created_at.isoformat(),
            "name": self.customer_name,
            "phone": self.customer_phone,
            "address": self.delivery_address,
            "subtotal": self.subtotal_paise // 100,
            "discount": self.discount_paise // 100,
            "delivery": self.delivery_paise // 100,
            "total": self.total_paise // 100,
            "items": [item.to_summary_line() for item in self.items],
            "item_details": [item.to_dict() for item in self.items],
        }