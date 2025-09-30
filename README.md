# SimplePOS Django

A lightweight Point of Sale (POS) and basic invoicing system built with Django. It allows you to look up a customer, add products to an order, charge against the customer's stored balance, and later generate an invoice summarizing successful orders.

---
## Contents
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Data Model](#data-model)
- [Request & UI Flow](#request--ui-flow)
- [Security & Validation Improvements](#security--validation-improvements)
- [Getting Started](#getting-started)
- [Environment & Configuration](#environment--configuration)
- [Running Migrations](#running-migrations)
- [Creating Sample Data](#creating-sample-data)
- [Order Processing Logic](#order-processing-logic)
- [Invoice Generation](#invoice-generation)
- [Front-End Behavior](#front-end-behavior)
- [Extending the System](#extending-the-system)
- [Troubleshooting](#troubleshooting)
- [Next Steps & Ideas](#next-steps--ideas)

---
## Features
- Customer lookup with ID and photo (optional) storage.
- Product catalog with pricing.
- Order creation from a dynamic front-end order builder.
- Secure server-side recomputation of totals (client total ignored).
- Balance control: deduct funds only if sufficient.
- Historical price snapshot per order item (`price_at_purchase`).
- Basic invoice generation listing all successful orders per customer.
- Quantity consolidation (multiple clicks of the same product become one line item internally).
- Form-based validation for customer lookup in both billing and invoice flows.
 - User authentication (register/login/logout) via Django auth.
 - Staff-only management pages for customers & products.
 - Audit field `Order.processed_by` storing which staff user processed an order.

---
## Tech Stack
- **Backend**: Django 4.2 LTS
- **Database**: SQLite (default; easy local dev) — can swap to PostgreSQL.
- **Static Assets**: Bootstrap 4 CDN, custom CSS & JS in `pos/static/`.
- **Images**: Managed via Django `ImageField` (Pillow required).

---
## Project Structure
```
SimplePOS-django/
  manage.py
  requirements.txt
  django_pos/           # Project settings & root URLs
  pos/                  # POS app: products, customers, orders
    models.py
    views.py
    forms.py
    templates/pos/*.html
    static/pos/ (css, js, images)
  invoice/              # Invoice app (reuses POS models)
    views.py
    forms.py
    templates/invoice/*.html
  media/                # Uploaded customer photos
  README.md             # (this file)
```

---
## Data Model
| Model | Purpose | Key Fields |
|-------|---------|------------|
| Product | Sellable item | `name`, `price` |
| Customer | Buyer with stored balance | `identity` (PK), `name`, `balance`, `photo` |
| Order | Purchase attempt | `customer`, `total_price`, `success`, `timestamp` |
| OrderItem | Specific product in an order | `order`, `product`, `quantity`, `price_at_purchase`, `timestamp` |
| (Added) Order.processed_by | Staff user who processed order | FK to `auth.User` (nullable) |

### Notes
- `price_at_purchase` preserves historical pricing if a product's price later changes.
- `quantity` consolidates repeated selections of the same product when an order is submitted.
- `total_price` is authoritative and computed server-side.

---
## Request & UI Flow
1. User visits `/` → Dashboard.
2. Click **Start Billing** → `/billing/` (form: enter Customer ID).
3. Submit valid customer ID → Product selection & order builder page.
4. Select products (JS builds a summary table).
5. Click **Bill** → POST `/billing/order` with product IDs only.
6. Server recomputes total & validates balance → returns success/failure.
7. For invoices: go to `/invoice/customer/`, enter Customer ID → see list of successful orders & total.

---
## Security & Validation Improvements
Implemented in refactor:
- Server recomputes totals (prevents tampering).
- Ignores client `total_price` field (removed from payload).
- Uses database row locking (`select_for_update`) for balance mutation.
- Wraps order creation & balance updates in a transaction.
- Validates customer ID via Django forms.
- Robust error responses and user-friendly template messages.
- Price & quantity snapshot per order line.

---
## Getting Started
### 1. Clone & Install
```
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Run Migrations
```
python manage.py makemigrations pos
python manage.py migrate
```

### 3. Create Superuser (optional)
```
python manage.py createsuperuser
```

### 4. Start Development Server
```
python manage.py runserver
```
Visit: http://127.0.0.1:8000/

Login & Registration:
- Visit `/accounts/register/` to create a user (auto logs in) or `/accounts/login/` to sign in.
- Logout at `/accounts/logout/`.

Staff Management Pages (requires `is_staff=True`):
- List Customers: `/manage/customers/`
- Add Customer: `/manage/customers/new/`
- List Products: `/manage/products/`
- Add Product: `/manage/products/new/`

Mark a user staff via admin (`/admin/`) or shell:
```python
from django.contrib.auth.models import User
u = User.objects.get(username='alice')
u.is_staff = True
u.save()
```

---
## Environment & Configuration
- Default settings target local development (`DEBUG=True`).
- Media uploads: stored under `media/` (ensure folder exists).
- Static collection (for production):
```
python manage.py collectstatic
```

### Environment Variables (Recommended)
Create a `.env` (if using `python-dotenv`) for:
```
SECRET_KEY=change_me
DEBUG=False
ALLOWED_HOSTS=yourdomain.com
```

---
## Running Migrations
Adding new fields (like `quantity`, `price_at_purchase`) requires generating migrations:
```
python manage.py makemigrations pos
python manage.py migrate
```

---
## Creating Sample Data
Use the Django shell:
```
python manage.py shell
```
```python
from pos.models import Product, Customer
Product.objects.create(name='Coffee', price=3.50)
Product.objects.create(name='Sandwich', price=6.25)
Customer.objects.create(identity=1, name='Alice', balance=50.00)
Customer.objects.create(identity=2, name='Bob', balance=20.00)
```

Upload photos via admin (run `python manage.py runserver` then visit `/admin/`).

---
## Order Processing Logic
Server steps when you submit an order:
1. Parse JSON with customer ID + list of product IDs.
2. Collapse duplicates → quantity map.
3. Fetch products in bulk; abort if any missing.
4. Sum authoritative prices using `Decimal`.
5. Lock customer row & check balance.
6. Create `Order` and `OrderItem` rows with price snapshot.
7. Deduct balance if sufficient; mark order success.
8. Return a template indicating result.

No client-supplied total is trusted.

---
## Invoice Generation
- Enter Customer ID in invoice form.
- Lists all successful orders (`success=True`).
- Displays aggregate total with two decimal precision using template filters.

---
## Front-End Behavior
- JavaScript (`pos/static/js/script.js`) dynamically builds the order summary.
- Maintains an array of selected product IDs; doesn't send total (computed server-side).
- CSRF token cloned properly for secure POST.

---
## Extending the System
| Goal | Suggested Change |
|------|------------------|
| Add quantities in UI | Modify JS to display counts instead of duplicate rows. |
| Per-order detailed invoice | Create an Order detail view rendering OrderItems. |
| REST API | Add Django REST Framework and expose endpoints. |
| Authentication | Wrap billing & invoice routes with `login_required`. |
| Reporting | Aggregate sales per day, per product. |
| Payment methods | Add field to Order (e.g., `payment_type`). |

---
## Troubleshooting
| Issue | Cause | Fix |
|-------|-------|-----|
| Customer not found | Invalid ID | Check `identity` exists or create in admin. |
| Image not loading | Missing media config | Ensure `MEDIA_URL` & `MEDIA_ROOT` and DEBUG mode or proper web server config. |
| Order always failing | Balance too low | Top up customer `balance`. |
| Migration errors | Model changed w/out migration | Run `makemigrations` + `migrate`. |

---
## Next Steps & Ideas
- Add automated tests (orders, insufficient balance, invoice totals).
- Introduce audit logging (who processed which order).
- Switch to PostgreSQL for production.
- Containerize with Docker.
- Add caching for product list.

---
## License
Internal/demo usage. Add a LICENSE file if distributing.

---
## Maintainers
Feel free to add contributor guidelines, code style rules, and PR conventions here.

---
**Enjoy building with SimplePOS!**
