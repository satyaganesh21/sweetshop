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
@main_bp.route("/robots.txt")
def robots_txt():
    content = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /api/\n"
        "Sitemap: https://sugarbliss.onrender.com/sitemap.xml\n"
    )
    return content, 200, {"Content-Type": "text/plain; charset=utf-8"}


@main_bp.route("/sitemap.xml")
def sitemap_xml():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://sugarbliss.onrender.com/</loc>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>
</urlset>"""
    return xml, 200, {"Content-Type": "application/xml; charset=utf-8"}