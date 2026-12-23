import re
from typing import Optional
from expenses.models import Category

# Keyword rules mapped to default category names
CATEGORY_RULES = {
    "Food & Dining": [
        "swiggy", "zomato", "restaurant", "cafe", "coffee", "starbucks",
        "mcdonald", "kfc", "domino", "pizza", "biryani", "grocer",
        "bigbasket", "blinkit", "zepto", "dmart", "supermarket",
    ],
    "Transport": [
        "uber", "ola", "rapido", "metro", "bus", "train", "irctc",
        "flight", "indigo", "petrol", "diesel", "fuel", "shell",
        "fastag", "parking", "toll",
    ],
    "Shopping": [
        "amazon", "flipkart", "myntra", "ajio", "meesho", "mall",
        "electronics", "croma", "reliance digital", "clothes", "shoes",
    ],
    "Bills & Utilities": [
        "electricity", "power", "water", "gas", "broadband", "wifi",
        "jio", "airtel", "vi", "recharge", "mobile bill", "rent",
        "maintenance", "insurance",
    ],
    "Entertainment": [
        "netflix", "prime video", "hotstar", "spotify", "youtube",
        "movie", "bookmyshow", "pvr", "inox", "gaming", "subscription",
    ],
    "Health": [
        "pharmacy", "apollo", "medplus", "hospital", "clinic",
        "doctor", "medicine", "lab", "gym", "fitness",
    ],
    "Education": [
        "course", "udemy", "coursera", "book", "tuition", "exam",
        "college", "fee", "stationery", "coaching",
    ],
}


def predict_category_name(description: str) -> Optional[str]:
    """
    Matches an expense description against keyword rules.
    Returns the matching category name or None if no rule matches.
    """
    if not description:
        return None

    normalized = description.lower()
    for category_name, keywords in CATEGORY_RULES.items():
        for keyword in keywords:
            # Use word boundary for short words to avoid false positives (e.g. "vi" in "movie")
            if len(keyword) <= 3:
                if re.search(rf"\b{re.escape(keyword)}\b", normalized):
                    return category_name
            elif keyword in normalized:
                return category_name
    return None


def auto_assign_category(user, description: str) -> Optional[Category]:
    """
    Finds a matching rule for the description and returns the user's
    Category object (creating it automatically if it doesn't exist yet).
    """
    category_name = predict_category_name(description)
    if not category_name:
        return None

    category, _ = Category.objects.get_or_create(
        user=user,
        name=category_name,
    )
    return category