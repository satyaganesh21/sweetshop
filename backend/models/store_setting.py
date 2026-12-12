from backend.extensions import db


class StoreSetting(db.Model):
    __tablename__ = "store_settings"

    id = db.Column(db.Integer, primary_key=True)
    whatsapp_number = db.Column(db.String(20), default="919999999999", nullable=False)
    instagram_url = db.Column(db.String(255), default="https://www.instagram.com/", nullable=False)
    facebook_url = db.Column(db.String(255), default="https://www.facebook.com/", nullable=False)
    delivery_fee_paise = db.Column(db.Integer, default=4000, nullable=False)       # ₹40
    free_delivery_paise = db.Column(db.Integer, default=99900, nullable=False)     # ₹999
    upi_enabled = db.Column(db.Boolean, default=True, nullable=False)

    @classmethod
    def get_settings(cls):
        setting = cls.query.first()
        if not setting:
            setting = cls()
            db.session.add(setting)
            db.session.commit()
        return setting

    def to_dict(self):
        return {
            "whatsappNumber": self.whatsapp_number,
            "instagramUrl": self.instagram_url,
            "facebookUrl": self.facebook_url,
            "deliveryFee": self.delivery_fee_paise // 100,
            "freeAbove": self.free_delivery_paise // 100,
            "upiEnabled": self.upi_enabled,
        }