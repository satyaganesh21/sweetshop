from datetime import datetime, timezone
from backend.extensions import db


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    method = db.Column(db.String(30), default="COD", nullable=False)
    status = db.Column(db.String(30), default="Pending", nullable=False)
    provider_reference = db.Column(db.String(120), default="", nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    order = db.relationship("Order", back_populates="payments")