import sys
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from backend.extensions import db
from backend.models import Category, Product, StoreSetting, User


@pytest.fixture
def app():
    test_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SECRET_KEY": "test-secret-key",
        }
    )

    with test_app.app_context():
        db.create_all()

        cat_trad = Category(slug="traditional", name="Traditional", is_active=True)
        cat_choc = Category(slug="chocolates", name="Chocolates", is_active=True)
        db.session.add_all([cat_trad, cat_choc])
        db.session.flush()

        p1 = Product(
            category_id=cat_trad.id,
            name="Premium Kaju Katli",
            description="Cashew fudge",
            weight="500g",
            price_paise=45000,
            stock=5,
            rating=5,
            reviews=100,
            image_primary="img1",
            image_secondary="img2",
            is_active=True,
        )
        p2 = Product(
            category_id=cat_choc.id,
            name="Dark Truffles",
            description="70% cocoa",
            weight="400g",
            price_paise=60000,
            stock=2,
            rating=5,
            reviews=50,
            image_primary="img3",
            image_secondary="img4",
            is_active=True,
        )
        db.session.add_all([p1, p2])

        admin = User(name="Admin", email="admin@sugarbliss.in", phone="9999999999", role="admin")
        admin.set_password("Admin@123")
        db.session.add(admin)

        StoreSetting.get_settings()
        db.session.commit()

    yield test_app

    with test_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()