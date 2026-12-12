from flask import Blueprint, jsonify, request
from backend.models import Category, Product

products_bp = Blueprint("products", __name__, url_prefix="/api/products")


@products_bp.route("", methods=["GET"])
def list_products():
    cat_slug = request.args.get("cat", "all").strip().lower()
    query_str = request.args.get("q", "").strip()
    sort_by = request.args.get("sort", "pop").strip().lower()

    q = Product.query.filter_by(is_active=True)

    if cat_slug and cat_slug != "all":
        q = q.join(Category).filter(Category.slug == cat_slug, Category.is_active.is_(True))

    if query_str:
        q = q.filter(Product.name.ilike(f"%{query_str}%"))

    if sort_by == "lo":
        q = q.order_by(Product.price_paise.asc())
    elif sort_by == "hi":
        q = q.order_by(Product.price_paise.desc())
    else:
        q = q.order_by(Product.reviews.desc())

    items = [p.to_dict() for p in q.all()]
    return jsonify({"products": items, "count": len(items)}), 200


@products_bp.route("/<int:product_id>", methods=["GET"])
def get_product(product_id):
    product = Product.query.filter_by(id=product_id, is_active=True).first_or_404()
    return jsonify(product.to_dict()), 200