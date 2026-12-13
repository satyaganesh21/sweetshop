import csv
import io
import os
import zipfile
from functools import wraps
from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func
from backend.extensions import db
from backend.models import Category, Order, OrderItem, Payment, Product, StoreSetting, User
from backend.services.notification_service import build_customer_whatsapp_url

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

ORDER_STATUSES = [
    "Placed",
    "Confirmed",
    "Preparing",
    "Dispatched",
    "Delivered",
    "Cancelled",
]
PAYMENT_STATUSES = ["Pending", "Paid", "Refunded"]
ALLOWED_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp")


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def _slugify_name(value):
    slug = "".join(ch if ch.isalnum() else "-" for ch in (value or "").lower()).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug


def _get_products_image_dir():
    products_dir = os.path.join(current_app.static_folder, "images", "products")
    os.makedirs(products_dir, exist_ok=True)
    return products_dir


def _list_product_images():
    products_dir = _get_products_image_dir()
    try:
        return {
            f.lower(): f
            for f in os.listdir(products_dir)
            if os.path.isfile(os.path.join(products_dir, f)) and f.lower().endswith(ALLOWED_IMAGE_EXTS)
        }
    except OSError:
        return {}


def _resolve_local_product_image(name, row_index, explicit_image="", existing_files=None):
    """Match an explicit filename, exact/slugged sweet name, or row number (1, 2, 3...) inside static/images/products/."""
    if existing_files is None:
        existing_files = _list_product_images()

    if explicit_image:
        if explicit_image.startswith(("http://", "https://", "/")):
            return explicit_image
        base_only = os.path.basename(explicit_image)
        _, ext = os.path.splitext(base_only)
        candidates = [base_only] if ext else [base_only + e for e in ALLOWED_IMAGE_EXTS]
        for cand in candidates:
            if cand.lower() in existing_files:
                return f"/static/images/products/{existing_files[cand.lower()]}"

    slug_dash = _slugify_name(name)
    slug_under = slug_dash.replace("-", "_")

    base_candidates = [
        (name or "").strip(),
        (name or "").strip().lower(),
        slug_dash,
        slug_under,
        str(row_index),
    ]

    for base in base_candidates:
        if not base:
            continue
        for ext in ALLOWED_IMAGE_EXTS:
            target = (base + ext).lower()
            if target in existing_files:
                return f"/static/images/products/{existing_files[target]}"

    return "/static/images/products/default.jpg"


@admin_bp.route("", methods=["GET"])
@admin_required
def dashboard():
    categories = Category.query.order_by(Category.id.asc()).all()
    products = Product.query.order_by(Product.id.desc()).all()
    orders = Order.query.order_by(Order.created_at.desc()).all()
    customers = (
        User.query.filter_by(role="customer")
        .order_by(User.created_at.desc())
        .all()
    )
    settings = StoreSetting.get_settings()

    total_revenue_paise = (
        db.session.query(func.coalesce(func.sum(Order.total_paise), 0))
        .filter(Order.status != "Cancelled")
        .scalar()
    )
    active_orders_count = sum(
        1 for o in orders if o.status not in ("Delivered", "Cancelled")
    )
    low_stock_products = [p for p in products if p.is_active and p.stock <= 5]

    wa_links = {o.id: build_customer_whatsapp_url(o) for o in orders}

    return render_template(
        "admin/dashboard.html",
        categories=categories,
        products=products,
        orders=orders,
        customers=customers,
        settings=settings,
        wa_links=wa_links,
        statuses=ORDER_STATUSES,
        payment_statuses=PAYMENT_STATUSES,
        total_revenue=total_revenue_paise // 100,
        active_orders_count=active_orders_count,
        low_stock_count=len(low_stock_products),
    )


@admin_bp.route("/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def update_order_status(order_id):
    order = db.session.get(Order, order_id)
    if not order:
        abort(404)

    new_status = request.form.get("status", "").strip()
    new_pay_status = request.form.get("payment_status", "").strip()

    if new_status not in ORDER_STATUSES:
        flash("Invalid order status selected.", "error")
        return redirect(url_for("admin.dashboard") + "#orders-sec")

    old_status = order.status
    if old_status != new_status:
        if new_status == "Cancelled" and old_status != "Cancelled":
            for item in order.items:
                if item.product:
                    item.product.stock += item.quantity
        elif old_status == "Cancelled" and new_status != "Cancelled":
            for item in order.items:
                if not item.product or item.product.stock < item.quantity:
                    flash(
                        f"Cannot reopen {order.order_code}: insufficient stock for {item.product_name}.",
                        "error",
                    )
                    return redirect(url_for("admin.dashboard") + "#orders-sec")
            for item in order.items:
                item.product.stock -= item.quantity

        order.status = new_status

    if new_pay_status in PAYMENT_STATUSES:
        if order.payments:
            order.payments[-1].status = new_pay_status
        else:
            db.session.add(Payment(order_id=order.id, method="COD", status=new_pay_status))

    db.session.commit()
    flash(f"Order {order.order_code} updated to {order.status}.", "ok")
    return redirect(url_for("admin.dashboard") + "#orders-sec")


@admin_bp.route("/settings", methods=["POST"])
@admin_required
def update_settings():
    settings = StoreSetting.get_settings()
    wa = "".join(ch for ch in request.form.get("whatsapp_number", "") if ch.isdigit())
    if len(wa) < 10:
        flash("Enter a valid WhatsApp number with country code (e.g. 919876543210).", "error")
        return redirect(url_for("admin.dashboard") + "#settings-sec")

    try:
        fee = int(request.form.get("delivery_fee", 40))
        free_above = int(request.form.get("free_above", 499))
    except ValueError:
        flash("Delivery fee and threshold must be whole numbers.", "error")
        return redirect(url_for("admin.dashboard") + "#settings-sec")

    if fee < 0 or free_above < 0:
        flash("Delivery amounts cannot be negative.", "error")
        return redirect(url_for("admin.dashboard") + "#settings-sec")

    settings.whatsapp_number = wa
    settings.instagram_url = request.form.get("instagram_url", "").strip() or "https://www.instagram.com/"
    settings.facebook_url = request.form.get("facebook_url", "").strip() or "https://www.facebook.com/"
    settings.delivery_fee_paise = fee * 100
    settings.free_delivery_paise = free_above * 100
    settings.upi_enabled = request.form.get("upi_enabled") == "on"

    db.session.commit()
    flash("Store & delivery settings saved.", "ok")
    return redirect(url_for("admin.dashboard") + "#settings-sec")


@admin_bp.route("/products/create", methods=["POST"])
@admin_required
def create_product():
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    weight = request.form.get("weight", "").strip()
    raw_primary = request.form.get("image_primary", "").strip()
    raw_secondary = request.form.get("image_secondary", "").strip()

    try:
        category_id = int(request.form.get("category_id", 0))
        price_rupees = int(request.form.get("price", 0))
        stock = int(request.form.get("stock", 0))
    except ValueError:
        flash("Price, stock, and category must be valid numbers.", "error")
        return redirect(url_for("admin.dashboard") + "#products-sec")

    category = db.session.get(Category, category_id)
    if not name or not description or not weight or not category:
        flash("Please fill in all required product fields.", "error")
        return redirect(url_for("admin.dashboard") + "#products-sec")
    if price_rupees <= 0 or stock < 0:
        flash("Price must be greater than ₹0 and stock cannot be negative.", "error")
        return redirect(url_for("admin.dashboard") + "#products-sec")

    existing_files = _list_product_images()
    image_primary = _resolve_local_product_image(
        name, Product.query.count() + 1, raw_primary, existing_files=existing_files
    )
    image_secondary = (
        _resolve_local_product_image(
            name, Product.query.count() + 1, raw_secondary, existing_files=existing_files
        )
        if raw_secondary
        else image_primary
    )

    product = Product(
        category_id=category.id,
        name=name,
        description=description,
        weight=weight,
        price_paise=price_rupees * 100,
        stock=stock,
        rating=5,
        reviews=1,
        image_primary=image_primary,
        image_secondary=image_secondary,
        is_active=True,
    )
    db.session.add(product)
    db.session.commit()
    flash(f"Added '{product.name}' to your menu.", "ok")
    return redirect(url_for("admin.dashboard") + "#products-sec")


@admin_bp.route("/products/<int:product_id>/update", methods=["POST"])
@admin_required
def update_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)

    try:
        price_rupees = int(request.form.get("price", product.price_rupees))
        stock = int(request.form.get("stock", product.stock))
    except ValueError:
        flash("Price and stock must be whole numbers.", "error")
        return redirect(url_for("admin.dashboard") + "#products-sec")

    if price_rupees <= 0 or stock < 0:
        flash("Price must be greater than ₹0 and stock cannot be negative.", "error")
        return redirect(url_for("admin.dashboard") + "#products-sec")

    name = request.form.get("name", "").strip()
    weight = request.form.get("weight", "").strip()
    description = request.form.get("description", "").strip()
    image_primary = request.form.get("image_primary", "").strip()
    image_secondary = request.form.get("image_secondary", "").strip()
    category_id = request.form.get("category_id", "").strip()

    if name:
        product.name = name
    if weight:
        product.weight = weight
    if description:
        product.description = description
    if image_primary:
        existing_files = _list_product_images()
        resolved = _resolve_local_product_image(
            product.name, product.id, image_primary, existing_files=existing_files
        )
        product.image_primary = resolved
        product.image_secondary = (
            _resolve_local_product_image(
                product.name, product.id, image_secondary, existing_files=existing_files
            )
            if image_secondary
            else resolved
        )
    if category_id.isdigit():
        cat = db.session.get(Category, int(category_id))
        if cat:
            product.category_id = cat.id

    product.price_paise = price_rupees * 100
    product.stock = stock
    product.is_active = request.form.get("is_active") == "on"
    db.session.commit()
    flash(f"Saved changes for '{product.name}'.", "ok")
    return redirect(url_for("admin.dashboard") + "#products-sec")


@admin_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)

    product_name = product.name
    has_orders = db.session.query(OrderItem.id).filter_by(product_id=product.id).first() is not None

    if has_orders:
        product.is_active = False
        product.stock = 0
        db.session.commit()
        flash(
            f"'{product_name}' is linked to past orders, so it was hidden from your storefront instead of deleted.",
            "ok",
        )
        return redirect(url_for("admin.dashboard") + "#products-sec")

    db.session.delete(product)
    db.session.commit()
    flash(f"Removed '{product_name}' from your menu.", "ok")
    return redirect(url_for("admin.dashboard") + "#products-sec")


@admin_bp.route("/products/sample-csv", methods=["GET"])
@admin_required
def download_sample_csv():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "name",
        "category",
        "weight",
        "price",
        "stock",
        "description",
    ])
    writer.writerow([
        "Atreyapuram Pootharekulu",
        "Traditional Sweets",
        "250g Box (10 Pcs)",
        "260",
        "20",
        "Paper-thin rice starch sheets folded with powdered organic jaggery, pure cow ghee, and crushed dry fruits. Shelf life: 15 days.",
    ])
    writer.writerow([
        "Bellam Sunnundalu",
        "Traditional Sweets",
        "250g Box (6 Pcs)",
        "180",
        "20",
        "Traditional West Godavari protein-rich laddus made from roasted black urad dal, organic bellam, and pure ghee. Shelf life: 20 days.",
    ])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=sugarbliss_products_template.csv"},
    )


@admin_bp.route("/products/bulk-upload", methods=["POST"])
@admin_required
def bulk_upload_products():
    file = request.files.get("csv_file")
    if not file or not file.filename.lower().endswith(".csv"):
        flash("Please upload a valid .csv file.", "error")
        return redirect(url_for("admin.dashboard") + "#products-sec")

    try:
        raw_bytes = file.read()
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1")

        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            flash("The uploaded CSV file is empty.", "error")
            return redirect(url_for("admin.dashboard") + "#products-sec")

        reader.fieldnames = [h.strip().lower() for h in reader.fieldnames]
        required_cols = {"name", "category", "weight", "price", "stock", "description"}
        missing = required_cols - set(reader.fieldnames)
        if missing:
            flash(f"Missing required CSV columns: {', '.join(sorted(missing))}", "error")
            return redirect(url_for("admin.dashboard") + "#products-sec")

        existing_files = _list_product_images()
        added_count = 0
        updated_count = 0
        skipped_rows = []
        item_index = 0

        for row_num, row in enumerate(reader, start=2):
            name = (row.get("name") or "").strip()
            cat_name = (row.get("category") or "").strip()
            weight = (row.get("weight") or "").strip()
            description = (row.get("description") or "").strip()
            explicit_img = (row.get("image") or row.get("image_primary") or "").strip()

            if not name and not cat_name:
                continue

            item_index += 1

            try:
                price_rupees = int(float((row.get("price") or "0").strip()))
                stock = int(float((row.get("stock") or "0").strip()))
            except ValueError:
                skipped_rows.append(f"Row {row_num} ({name or 'unnamed'}): invalid price/stock")
                continue

            if not name or not cat_name or not weight or not description or price_rupees <= 0 or stock < 0:
                skipped_rows.append(f"Row {row_num} ({name or 'unnamed'}): incomplete or invalid fields")
                continue

            image_primary = _resolve_local_product_image(
                name, item_index, explicit_img, existing_files=existing_files
            )
            raw_secondary = (row.get("image_secondary") or "").strip()
            image_secondary = (
                _resolve_local_product_image(
                    name, item_index, raw_secondary, existing_files=existing_files
                )
                if raw_secondary
                else image_primary
            )

            slug = _slugify_name(cat_name)
            category = Category.query.filter(
                (func.lower(Category.name) == cat_name.lower()) | (Category.slug == slug)
            ).first()
            if not category:
                category = Category(name=cat_name, slug=slug or "general", is_active=True)
                db.session.add(category)
                db.session.flush()

            existing = Product.query.filter(
                func.lower(Product.name) == name.lower(),
                func.lower(Product.weight) == weight.lower(),
            ).first()

            if existing:
                existing.category_id = category.id
                existing.price_paise = price_rupees * 100
                existing.stock = stock
                existing.image_primary = image_primary
                existing.image_secondary = image_secondary
                existing.description = description
                existing.is_active = True
                updated_count += 1
            else:
                db.session.add(
                    Product(
                        category_id=category.id,
                        name=name,
                        description=description,
                        weight=weight,
                        price_paise=price_rupees * 100,
                        stock=stock,
                        rating=5,
                        reviews=1,
                        image_primary=image_primary,
                        image_secondary=image_secondary,
                        is_active=True,
                    )
                )
                added_count += 1

        db.session.commit()
        summary = (
            f"Bulk import complete: {added_count} added, {updated_count} updated "
            "(matched photos from static/images/products/)."
        )
        if skipped_rows:
            summary += f" Skipped {len(skipped_rows)} row(s): " + "; ".join(skipped_rows[:3])
        flash(summary, "ok" if (added_count or updated_count) else "error")
    except Exception as exc:
        db.session.rollback()
        flash(f"CSV import failed: {exc}", "error")

    return redirect(url_for("admin.dashboard") + "#products-sec")


@admin_bp.route("/products/bulk-zip", methods=["POST"])
@admin_required
def bulk_upload_zip():
    zip_file = request.files.get("zip_file")
    if not zip_file or not zip_file.filename.lower().endswith(".zip"):
        flash("Please upload a valid .zip archive containing product images.", "error")
        return redirect(url_for("admin.dashboard") + "#products-sec")

    try:
        products_dir = _get_products_image_dir()
        extracted_stems = {}
        skipped_entries = 0

        with zipfile.ZipFile(io.BytesIO(zip_file.read()), "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                # Skip macOS metadata and hidden files
                parts = [p for p in info.filename.replace("\\", "/").split("/") if p]
                if not parts or "__MACOSX" in parts or parts[-1].startswith("."):
                    continue

                clean_name = os.path.basename(parts[-1])
                stem, ext = os.path.splitext(clean_name)
                ext_lower = ext.lower()
                if ext_lower not in ALLOWED_IMAGE_EXTS or not stem:
                    skipped_entries += 1
                    continue

                # Prevent path traversal and keep lowercase filename for Linux consistency
                safe_filename = _slugify_name(stem) + ext_lower
                if not safe_filename.startswith("."):
                    dest_path = os.path.join(products_dir, safe_filename)
                    data = zf.read(info)
                    with open(dest_path, "wb") as out_f:
                        out_f.write(data)

                    extracted_stems[stem.lower()] = f"/static/images/products/{safe_filename}"
                    extracted_stems[_slugify_name(stem)] = f"/static/images/products/{safe_filename}"
                    extracted_stems[_slugify_name(stem).replace("-", "_")] = (
                        f"/static/images/products/{safe_filename}"
                    )

        if not extracted_stems:
            flash("No supported image files (.jpg, .jpeg, .png, .webp) were found inside the ZIP.", "error")
            return redirect(url_for("admin.dashboard") + "#products-sec")

        all_products = Product.query.order_by(Product.id.asc()).all()
        matched_count = 0

        for idx, product in enumerate(all_products, start=1):
            candidates = [
                (product.name or "").strip().lower(),
                _slugify_name(product.name),
                _slugify_name(product.name).replace("-", "_"),
                str(idx),
                str(product.id),
            ]
            chosen_url = None
            for cand in candidates:
                if cand and cand in extracted_stems:
                    chosen_url = extracted_stems[cand]
                    break

            if chosen_url:
                product.image_primary = chosen_url
                if not product.image_secondary or product.image_secondary.endswith("/default.jpg"):
                    product.image_secondary = chosen_url
                matched_count += 1

        db.session.commit()
        unique_images = len({v for v in extracted_stems.values()})
        msg = f"ZIP extracted ({unique_images} image(s)) and linked to {matched_count} product(s)."
        if skipped_entries:
            msg += f" Ignored {skipped_entries} non-image entry/entries."
        flash(msg, "ok")
    except zipfile.BadZipFile:
        flash("The uploaded file is not a valid ZIP archive.", "error")
    except Exception as exc:
        db.session.rollback()
        flash(f"ZIP image upload failed: {exc}", "error")

    return redirect(url_for("admin.dashboard") + "#products-sec")


@admin_bp.route("/categories/create", methods=["POST"])
@admin_required
def create_category():
    name = request.form.get("name", "").strip()
    slug = request.form.get("slug", "").strip().lower().replace(" ", "-")
    if not slug and name:
        slug = _slugify_name(name)

    if not name or not slug:
        flash("Category name is required.", "error")
        return redirect(url_for("admin.dashboard") + "#categories-sec")
    if Category.query.filter_by(slug=slug).first():
        flash(f"Category '{slug}' already exists.", "error")
        return redirect(url_for("admin.dashboard") + "#categories-sec")

    db.session.add(Category(name=name, slug=slug, is_active=True))
    db.session.commit()
    flash(f"Added category '{name}'.", "ok")
    return redirect(url_for("admin.dashboard") + "#categories-sec")


@admin_bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@admin_required
def delete_category(category_id):
    category = db.session.get(Category, category_id)
    if not category:
        abort(404)

    if category.products:
        flash(
            f"Cannot delete '{category.name}' while it still has {len(category.products)} product(s). Move or remove those products first.",
            "error",
        )
        return redirect(url_for("admin.dashboard") + "#categories-sec")

    cat_name = category.name
    db.session.delete(category)
    db.session.commit()
    flash(f"Removed category '{cat_name}'.", "ok")
    return redirect(url_for("admin.dashboard") + "#categories-sec")