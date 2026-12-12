# SugarBliss – Full-Stack Sweets & Bakery E-Commerce App

A full-stack e-commerce web application built for **SugarBliss** (Bhimavaram, Andhra Pradesh) using Python, Flask, SQLAlchemy, and SQLite.

## Features
- **Storefront & Themes:** Dynamic product filtering, search, sorting, cart drawer, promo codes (`SWEET20`, `FREESHIP`), and switchable Royal, Saffron, and Emerald themes.
- **Customer Authentication:** Session-based registration and login powered by `Flask-Login` and `werkzeug.security` password hashing.
- **Transactional Checkout:** Server-side price recalculation, atomic SQLite stock deduction (`with_for_update`), oversell prevention, COD & UPI-on-Delivery support, and live **My Orders** tracking.
- **Protected Admin Dashboard (`/admin`):** Role-based access control for managing orders (`Placed` → `Delivered` / `Cancelled` with automatic stock restoration), payment statuses, inventory, categories, WhatsApp customer notifications, and live store settings.
- **Automated Testing:** Pytest suite verifying authentication, product APIs, order isolation, stock deduction, and admin access control.

## Local Setup
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
python database/seed.py
python run.py
