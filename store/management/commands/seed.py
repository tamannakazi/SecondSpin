from django.core.management.base import BaseCommand

from store.models import Product, User


class Command(BaseCommand):
    help = "Wipe and reload demo data: an admin, two sellers, a customer, and sample products."

    def handle(self, *args, **options):
        Product.objects.all().delete()
        User.objects.all().delete()

        admin = User.objects.create_superuser(
            username="admin", email="admin@secondspin.com", password="admin123",
        )
        admin.role = "admin"
        admin.phone = "9999999999"
        admin.address = "Pune, Maharashtra"
        admin.save()

        priya = User.objects.create_user(
            username="priya_seller", email="priya@example.com", password="seller123",
            role="seller", phone="9876500001", address="Kothrud, Pune",
        )
        rahul = User.objects.create_user(
            username="rahul_seller", email="rahul@example.com", password="seller123",
            role="seller", phone="9876500002", address="Baner, Pune",
        )
        User.objects.create_user(
            username="anita_customer", email="anita@example.com", password="customer123",
            role="customer", phone="9876500003", address="Viman Nagar, Pune",
        )

        products = [
            (priya, "Denim Jacket", "Lightly worn blue denim jacket, size M.", "Clothing", "Good", 799, "approved"),
            (priya, "Classic Novels Bundle (5 books)", "Set of five well-loved paperback classics.", "Books", "Fair", 450, "approved"),
            (priya, "Leather Handbag", "Genuine leather handbag, barely used.", "Accessories", "Like New", 1299, "pending"),
            (rahul, "Table Lamp", "Ceramic base table lamp, works perfectly.", "Household Goods", "Good", 550, "approved"),
            (rahul, "Wool Sweater", "Warm wool sweater, size L.", "Clothing", "Well Loved", 350, "approved"),
            (rahul, "Study Table", "Compact wooden study table, minor scratches.", "Household Goods", "Fair", 2200, "pending"),
        ]
        for seller, name, desc, category, condition, price, status in products:
            Product.objects.create(
                seller=seller, name=name, description=desc, category=category,
                condition=condition, price=price, status=status,
            )

        self.stdout.write(self.style.SUCCESS("Database seeded successfully with demo accounts:"))
        self.stdout.write("  Admin    -> username: admin           password: admin123")
        self.stdout.write("  Seller   -> username: priya_seller     password: seller123")
        self.stdout.write("  Seller   -> username: rahul_seller     password: seller123")
        self.stdout.write("  Customer -> username: anita_customer   password: customer123")
        self.stdout.write(self.style.WARNING(
            "No product photos were seeded (image galleries are uploaded via the seller UI). "
        ))
