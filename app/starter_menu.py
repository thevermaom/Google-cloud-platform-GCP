"""
starter_menu.py: the dishes added to the database the first time the app starts.
After that, the menu lives in Cloud SQL (table: menu_items).
"""

# Each line is one dish: (category, name, description, price in rupees, emoji, vegetarian?)
STARTER_MENU = [
    # ---- Starters ----
    ("Starters", "Paneer Tikka", "Chargrilled cottage cheese with peppers and onion", 240, "🍢", True),
    ("Starters", "Chicken 65", "Crispy, spicy fried chicken with curry leaves", 260, "🍗", False),
    ("Starters", "Samosa (2 pcs)", "Flaky pastry with spiced potato and peas", 80, "🥟", True),
    ("Starters", "Masala Fries", "Fries tossed in chaat masala", 120, "🍟", True),
    # ---- Mains ----
    ("Mains", "Butter Chicken", "Tandoori chicken in a creamy tomato gravy", 340, "🍛", False),
    ("Mains", "Dal Makhani", "Black lentils slow-cooked with butter and cream", 220, "🥣", True),
    ("Mains", "Palak Paneer", "Cottage cheese in a smooth spinach gravy", 250, "🥬", True),
    ("Mains", "Chicken Biryani", "Fragrant basmati layered with spiced chicken", 320, "🍚", False),
    ("Mains", "Veg Biryani", "Basmati rice with garden vegetables and saffron", 260, "🍚", True),
    # ---- Breads & Rice ----
    ("Breads & Rice", "Butter Naan", "Soft tandoor bread brushed with butter", 50, "🫓", True),
    ("Breads & Rice", "Garlic Naan", "Tandoor bread with garlic and coriander", 60, "🧄", True),
    ("Breads & Rice", "Jeera Rice", "Basmati rice tempered with cumin", 140, "🍚", True),
    # ---- Desserts & Drinks ----
    ("Desserts & Drinks", "Gulab Jamun", "Warm milk dumplings in rose syrup", 90, "🍡", True),
    ("Desserts & Drinks", "Mango Lassi", "Chilled yoghurt drink with Alphonso mango", 110, "🥭", True),
    ("Desserts & Drinks", "Masala Chai", "Spiced Indian tea with milk", 40, "☕", True),
]
