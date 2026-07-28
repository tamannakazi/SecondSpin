# SecondSpin

## 1. Setup

Requires **Python 3.10+**.

```bash
cd secondspin_django
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Create the database

```bash
python manage.py makemigrations store
python manage.py migrate
python manage.py seed          # loads demo admin/seller/customer accounts
```

Demo logins after seeding:

| Role     | Username        | Password      |
|----------|-----------------|---------------|
| Admin    | `admin`         | `admin123`    |
| Seller   | `priya_seller`  | `seller123`   |
| Seller   | `rahul_seller`  | `seller123`   |
| Customer | `anita_customer`| `customer123` |

`seed` wipes and reloads every time you run it. No product photos are
seeded — upload some through the seller "List New Product" form to see the
gallery in action.

## 3. Run the app

```bash
python manage.py runserver
```

Open **http://127.0.0.1:8000**. The Django built-in admin site (separate
from the in-app Admin Dashboard) is at **http://127.0.0.1:8000/django-admin/**
— log in with the `admin`/`admin123` account for a spreadsheet-style view
of every table.

## 4. Turning on real Stripe payments

By default `STRIPE_SECRET_KEY` and `STRIPE_PUBLIC_KEY` are unset, so
checkout uses the simulated payment form. To use real Stripe test-mode
payments:

1. Create a free account at https://dashboard.stripe.com/register and grab
   your **test mode** keys from the Developers → API keys page.
2. Set them as environment variables before starting the server:

   ```bash
   export STRIPE_SECRET_KEY=sk_test_xxxxxxxx
   export STRIPE_PUBLIC_KEY=pk_test_xxxxxxxx
   python manage.py runserver
   ```

   (Windows PowerShell: `$env:STRIPE_SECRET_KEY="sk_test_..."`)

3. Now clicking "Make Payment" on an order redirects to a real Stripe
   Checkout page (test card number `4242 4242 4242 4242`, any future
   expiry/CVC). On success it redirects back and marks the order paid.
4. For production reliability, also set up a Stripe webhook pointing at
   `/stripe/webhook/` and set `STRIPE_WEBHOOK_SECRET` — this confirms
   payment server-side even if the customer closes the tab before the
   redirect completes. The success-page redirect handles this for local
   testing without a webhook.

Amounts are sent to Stripe in INR (`currency: "inr"`) — change that in
`store/views.py` (`order_payment`) if you need a different currency.

## Project structure

```
secondspin_django/
├── manage.py
├── secondspin/             # project settings, urls, wsgi
├── store/                  # the whole app
│   ├── models.py            # User, Product, ProductImage, Cart, Order...
│   ├── views.py              # all view logic incl. Stripe integration
│   ├── forms.py
│   ├── urls.py
│   ├── admin.py               # registers models with /django-admin/
│   ├── context_processors.py   # cart item count for the navbar
│   ├── management/commands/seed.py
│   └── templates/store/         # Bootstrap 5 templates
├── static/css/style.css
├── media/                    # uploaded product photos land here
└── requirements.txt
```


Most likely culprits, roughly in order of likelihood:
- A missing `{% load static %}` or template variable typo — Django will
  show you the exact template and line number.
- Forgetting `pip install -r requirements.txt` inside an activated venv.
- Running `runserver` before `makemigrations`/`migrate`.


