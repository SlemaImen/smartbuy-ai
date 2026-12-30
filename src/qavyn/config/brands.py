"""Brand names and product-line aliases used to recognize brands in text."""

import re

BRANDS = (
    "HP", "Lenovo", "Dell", "Acer", "ASUS", "Apple", "MSI", "Samsung", "LG",
    "Xiaomi", "Google", "OnePlus", "Oppo", "Honor", "Huawei", "Motorola", "Nokia",
    "Realme", "Fairphone", "Nothing Phone", "Sony", "Bose", "JBL", "Sennheiser", "Philips",
    "Panasonic", "TCL", "Hisense", "Microsoft", "Nintendo", "Canon", "Nikon",
    "Fujifilm", "Garmin", "Fitbit", "Logitech", "Razer", "Medion", "Dyson", "Bosch",
    "Epson", "Brother", "Marshall", "Anker",
)

ALIASES = {
    "iphone": "Apple", "ipad": "Apple", "macbook": "Apple", "airpods": "Apple",
    "galaxy": "Samsung", "pixel": "Google", "thinkpad": "Lenovo", "ideapad": "Lenovo",
    "redmi": "Xiaomi", "poco": "Xiaomi", "playstation": "Sony", "xbox": "Microsoft",
}


def find_brands(text: str) -> list[str]:
    found = [b for b in BRANDS if re.search(rf"\b{re.escape(b)}\b", text, re.I)]
    for alias, brand in ALIASES.items():
        if brand not in found and re.search(rf"\b{alias}\b", text, re.I):
            found.append(brand)
    return found
