from flask import Blueprint, jsonify, render_template
from backend.models import Category, Product, StoreSetting

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    categories = Category.query.filter_by(is_active=True).order_by(Category.id).all()
    products = Product.query.filter_by(is_active=True).order_by(Product.id).all()
    settings = StoreSetting.get_settings()
    return render_template(
        "index.html",
        categories_data=[["all", "All sweets"]] + [[c.slug, c.name] for c in categories],
        products_data=[p.to_dict() for p in products],
        store_config=settings.to_dict(),
    )


@main_bp.route("/health")
def health():
    return jsonify({"status": "ok", "service": "SugarBliss"}), 200