import secrets

from sqlalchemy.orm import Session

from .auth import hash_secret
from .models import DiningTable, MenuItem, Printer, Staff


def seed_initial_data(db: Session) -> None:
    if db.query(DiningTable).count() == 0:
        for num in range(1, 6):
            db.add(
                DiningTable(
                    number=num,
                    label=f"Table {num}",
                    qr_token=secrets.token_hex(12),
                    status="AVAILABLE",
                )
            )

    if db.query(Staff).count() == 0:
        default_pw = hash_secret("demo123")
        staff_members = [
            Staff(name="Arjun Mehta", username="arjun", password_hash=default_pw, role="SERVER", is_on_shift=True),
            Staff(name="Priya Nair", username="priya", password_hash=default_pw, role="SERVER", is_on_shift=True),
            Staff(name="Chef Vikram", username="kitchen", password_hash=default_pw, role="KITCHEN", is_on_shift=True),
            Staff(name="Rohan (Bar)", username="bar", password_hash=default_pw, role="BAR", is_on_shift=True),
            Staff(
                name="Manager Kavita",
                username="manager",
                password_hash=default_pw,
                pin_code=hash_secret("1234"),
                role="MANAGER",
                is_on_shift=True,
            ),
        ]
        db.add_all(staff_members)

    if db.query(MenuItem).count() == 0:
        items = [
            MenuItem(
                name="Paneer Tikka",
                description="Char-grilled cottage cheese cubes marinated in hung curd & spices",
                category="Starters",
                price=240.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="VEG",
                variants=[{"name": "Half (4 pcs)", "price_delta": -70}, {"name": "Full (8 pcs)", "price_delta": 0}],
                modifiers=[{"name": "Jain (No Onion/Garlic)", "price_delta": 0}, {"name": "Extra Mint Chutney", "price_delta": 20}],
            ),
            MenuItem(
                name="Crispy Corn Pepper",
                description="Golden fried sweet corn tossed with crushed black pepper and scallions",
                category="Starters",
                price=190.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="VEGAN",
                variants=[],
                modifiers=[{"name": "Extra Spicy", "price_delta": 0}],
            ),
            MenuItem(
                name="Chicken 65",
                description="South Indian spiced crispy chicken bites with curry leaves",
                category="Starters",
                price=280.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="NON_VEG",
                variants=[],
                modifiers=[{"name": "Boneless", "price_delta": 30}, {"name": "Extra Spicy", "price_delta": 0}],
            ),
            MenuItem(
                name="Masala Dosa",
                description="Crisp fermented rice crepe stuffed with spiced potato masala, sambar & chutneys",
                category="South Indian",
                price=140.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="VEG",
                variants=[{"name": "Regular", "price_delta": 0}, {"name": "Ghee Roast", "price_delta": 40}],
                modifiers=[{"name": "Extra Sambar", "price_delta": 0}, {"name": "Cheese Topping", "price_delta": 35}],
            ),
            MenuItem(
                name="Butter Chicken",
                description="Tandoori chicken simmered in rich velvety tomato-fenugreek gravy",
                category="Mains",
                price=340.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="NON_VEG",
                variants=[{"name": "Half", "price_delta": -100}, {"name": "Full", "price_delta": 0}],
                modifiers=[{"name": "Mild Spice", "price_delta": 0}],
            ),
            MenuItem(
                name="Dal Makhani",
                description="24-hour slow-cooked black lentils finished with white butter and cream",
                category="Mains",
                price=260.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="VEG",
                variants=[],
                modifiers=[{"name": "Jain Style", "price_delta": 0}],
            ),
            MenuItem(
                name="Garlic Naan",
                description="Tandoor-baked flatbread brushed with roasted garlic butter",
                category="Breads",
                price=75.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="VEG",
                variants=[],
                modifiers=[{"name": "Extra Butter", "price_delta": 15}],
            ),
            MenuItem(
                name="Hyderabadi Veg Biryani",
                description="Fragrant basmati rice dum-cooked with saffron, veggies, and raita",
                category="Rice & Biryani",
                price=290.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="VEG",
                variants=[],
                modifiers=[{"name": "Extra Raita", "price_delta": 25}],
            ),
            MenuItem(
                name="Fresh Lime Soda",
                description="Chilled sparkling lime cooler — sweet, salted, or mixed",
                category="Beverages",
                price=90.0,
                tax_rate=5.0,
                station="bar",
                diet_type="VEGAN",
                variants=[{"name": "Sweet", "price_delta": 0}, {"name": "Salted", "price_delta": 0}, {"name": "Mix", "price_delta": 0}],
                modifiers=[{"name": "Less Ice", "price_delta": 0}, {"name": "No Sugar", "price_delta": 0}],
            ),
            MenuItem(
                name="Classic Virgin Mojito",
                description="Muddled fresh mint, lime wedges, cane sugar, and club soda",
                category="Beverages",
                price=150.0,
                tax_rate=5.0,
                station="bar",
                diet_type="VEGAN",
                variants=[],
                modifiers=[{"name": "Less Ice", "price_delta": 0}],
            ),
            MenuItem(
                name="Filter Coffee",
                description="Authentic South Indian degree coffee frothed in brass davara",
                category="Beverages",
                price=70.0,
                tax_rate=5.0,
                station="bar",
                diet_type="VEG",
                variants=[],
                modifiers=[{"name": "Less Sugar", "price_delta": 0}, {"name": "No Sugar", "price_delta": 0}],
            ),
            MenuItem(
                name="Gulab Jamun (2 pcs)",
                description="Warm khoya dumplings soaked in cardamom-rose syrup",
                category="Desserts",
                price=110.0,
                tax_rate=5.0,
                station="kitchen",
                diet_type="VEG",
                variants=[],
                modifiers=[{"name": "With Vanilla Ice Cream", "price_delta": 50}],
            ),
        ]
        db.add_all(items)

    if db.query(Printer).count() == 0:
        db.add_all(
            [
                Printer(
                    name="Virtual Counter Printer (80mm)",
                    type="VIRTUAL",
                    address="browser://virtual-counter",
                    paper_width=80,
                    location="counter",
                    is_default=True,
                ),
                Printer(
                    name="Virtual Kitchen KOT (80mm)",
                    type="VIRTUAL",
                    address="browser://virtual-kitchen",
                    paper_width=80,
                    location="kitchen",
                    is_default=True,
                ),
                Printer(
                    name="Virtual Bar KOT (58mm)",
                    type="VIRTUAL",
                    address="browser://virtual-bar",
                    paper_width=58,
                    location="bar",
                    is_default=True,
                ),
                Printer(
                    name="LAN Counter Printer (80mm)",
                    type="NETWORK",
                    address="192.168.1.50:9100",
                    paper_width=80,
                    location="counter",
                    is_default=False,
                ),
            ]
        )

    db.commit()
