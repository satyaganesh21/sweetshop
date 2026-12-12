from backend.extensions import db


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    weight = db.Column(db.String(60), nullable=False)
    price_paise = db.Column(db.Integer, nullable=False)  # Stored in integer paise
    stock = db.Column(db.Integer, default=0, nullable=False)
    rating = db.Column(db.Integer, default=5, nullable=False)
    reviews = db.Column(db.Integer, default=0, nullable=False)
    image_primary = db.Column(db.String(255), nullable=False)
    image_secondary = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    category = db.relationship("Category", back_populates="products")

    @property
    def price_rupees(self):
        return self.price_paise // 100

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "price": self.price_rupees,
            "price_paise": self.price_paise,
            "cat": self.category.slug,
            "category_name": self.category.name,
            "weight": self.weight,
            "rating": self.rating,
            "reviews": self.reviews,
            "stock": self.stock,
            "imgs": [self.image_primary, self.image_secondary],
            "desc": self.description,
        }