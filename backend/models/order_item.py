from backend.extensions import db


class OrderItem(db.Model):
    __tablename__ = "order_items"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    product_name = db.Column(db.String(120), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price_paise = db.Column(db.Integer, nullable=False)
    line_total_paise = db.Column(db.Integer, nullable=False)

    order = db.relationship("Order", back_populates="items")
    product = db.relationship("Product")

    def to_summary_line(self):
        rupees = self.line_total_paise // 100
        return f"• {self.product_name} × {self.quantity} = ₹{rupees:,}"

    def to_dict(self):
        return {
            "product_id": self.product_id,
            "name": self.product_name,
            "quantity": self.quantity,
            "unit_price": self.unit_price_paise // 100,
            "line_total": self.line_total_paise // 100,
        }