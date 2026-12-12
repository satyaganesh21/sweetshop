import sys
from pathlib import Path

# Allow running directly via `python database/seed.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from backend.extensions import db
from backend.models import Category, Product, User

INITIAL_CATEGORIES = [
    {"slug": "traditional", "name": "Traditional"},
    {"slug": "chocolates", "name": "Chocolates"},
    {"slug": "baked", "name": "Baked"},
]

INITIAL_PRODUCTS = [
    {"name": "Premium Kaju Katli", "price": 450, "cat": "traditional", "weight": "500g box", "rating": 5, "reviews": 142, "stock": 8, "imgs": ["1605197585662-7934c9c74577", "1587314168485-3236d6710814"], "desc": "Silky cashew fudge, finished with edible silver leaf."},
    {"name": "Assorted Chocolate Box", "price": 699, "cat": "chocolates", "weight": "750g hamper", "rating": 4, "reviews": 98, "stock": 5, "imgs": ["1549007994-cb92caef5dfd", "1544967082-d9d25d867d66"], "desc": "A gift-ready mix of milk, dark and filled chocolates."},
    {"name": "French Macarons", "price": 520, "cat": "baked", "weight": "6 pieces", "rating": 5, "reviews": 210, "stock": 12, "imgs": ["1569864358642-9d1684040f43", "1578985545062-69928b1d9587"], "desc": "Crisp shells, soft centres, in six assorted flavours."},
    {"name": "Gulab Jamun", "price": 320, "cat": "traditional", "weight": "8 pieces, 1kg tin", "rating": 4, "reviews": 84, "stock": 3, "imgs": ["1626132647523-66f5bf380027", "1505576399279-565b52d4ac71"], "desc": "Soft khoya dumplings soaked in cardamom sugar syrup."},
    {"name": "Dark Chocolate Truffles", "price": 580, "cat": "chocolates", "weight": "400g tray", "rating": 5, "reviews": 67, "stock": 0, "imgs": ["1544967082-d9d25d867d66", "1549007994-cb92caef5dfd"], "desc": "Rich 70% cocoa ganache rolled in cocoa powder."},
    {"name": "Frosted Cupcake Trio", "price": 360, "cat": "baked", "weight": "3 pieces", "rating": 4, "reviews": 115, "stock": 7, "imgs": ["1578985545062-69928b1d9587", "1569864358642-9d1684040f43"], "desc": "Vanilla sponge with buttercream frosting, baked daily."},
    {"name": "Ghee Motichoor Laddoo", "price": 380, "cat": "traditional", "weight": "500g pack", "rating": 5, "reviews": 189, "stock": 15, "imgs": ["1534080564583-6be75777b70a", "1605197585662-7934c9c74577"], "desc": "Fine boondi pearls bound with pure ghee and saffron."},
    {"name": "Milk Cake", "price": 420, "cat": "traditional", "weight": "500g box", "rating": 4, "reviews": 76, "stock": 10, "imgs": ["1505576399279-565b52d4ac71", "1626132647523-66f5bf380027"], "desc": "Slow-cooked caramelised milk sweet with a grainy bite."},
    {"name": "White Chocolate Bark", "price": 480, "cat": "chocolates", "weight": "350g bag", "rating": 4, "reviews": 54, "stock": 6, "imgs": ["1511381939415-e44015466834", "1549007994-cb92caef5dfd"], "desc": "Creamy white chocolate loaded with nuts and dried fruit."},
    {"name": "Artisanal Pralines", "price": 750, "cat": "chocolates", "weight": "12 piece box", "rating": 5, "reviews": 43, "stock": 4, "imgs": ["1548907040-4d42b52115ca", "1544967082-d9d25d867d66"], "desc": "Hand-filled hazelnut and almond pralines in a luxury box."},
    {"name": "Red Velvet Brownies", "price": 440, "cat": "baked", "weight": "4 pieces", "rating": 5, "reviews": 112, "stock": 8, "imgs": ["1564355808539-22fda35bed7e", "1578985545062-69928b1d9587"], "desc": "Fudgy red velvet brownies with cream cheese swirl."},
    {"name": "Vanilla Bean Scones", "price": 280, "cat": "baked", "weight": "6 pieces", "rating": 4, "reviews": 62, "stock": 14, "imgs": ["1550617931-e17a7b70dce2", "1569864358642-9d1684040f43"], "desc": "Buttery scones flecked with real vanilla bean."},
    {"name": "Ghee Mysore Pak", "price": 490, "cat": "traditional", "weight": "500g box", "rating": 5, "reviews": 245, "stock": 9, "imgs": ["1587314168485-3236d6710814", "1534080564583-6be75777b70a"], "desc": "Melt-in-the-mouth gram flour fudge made with plenty of ghee."},
    {"name": "Hazelnut Ganache Macarons", "price": 540, "cat": "baked", "weight": "6 pieces", "rating": 5, "reviews": 88, "stock": 11, "imgs": ["1558961309-dbdf660084dd", "1569864358642-9d1684040f43"], "desc": "Chocolate shells filled with hazelnut ganache."},
]


def seed_database():
    app = create_app()
    with app.app_context():
        db.create_all()

        cat_map = {}
        for c_data in INITIAL_CATEGORIES:
            category = Category.query.filter_by(slug=c_data["slug"]).first()
            if not category:
                category = Category(slug=c_data["slug"], name=c_data["name"])
                db.session.add(category)
                db.session.flush()
            cat_map[c_data["slug"]] = category

        added = 0
        for p_data in INITIAL_PRODUCTS:
            exists = Product.query.filter_by(name=p_data["name"]).first()
            if not exists:
                product = Product(
                    category_id=cat_map[p_data["cat"]].id,
                    name=p_data["name"],
                    description=p_data["desc"],
                    weight=p_data["weight"],
                    price_paise=p_data["price"] * 100,
                    stock=p_data["stock"],
                    rating=p_data["rating"],
                    reviews=p_data["reviews"],
                    image_primary=p_data["imgs"][0],
                    image_secondary=p_data["imgs"][1],
                    is_active=True,
                )
                db.session.add(product)
                added += 1

        admin_email = "admin@sugarbliss.in"
        if not User.query.filter_by(email=admin_email).first():
            admin = User(
                name="SugarBliss Admin",
                email=admin_email,
                phone="9999999999",
                role="admin",
            )
            admin.set_password("Admin@123")
            db.session.add(admin)

        db.session.commit()
        print(f"Seed complete: {len(cat_map)} categories, {added} new products, admin ready.")


if __name__ == "__main__":
    seed_database()