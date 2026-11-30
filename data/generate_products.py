import json
import random
from pathlib import Path

PRODUCT_DATA = {
    "Electronics": {
        "subcategories": {
            "Mobiles": ["Smartphone", "Android Phone", "5G Phone"],
            "Computers": ["Laptop", "Desktop PC", "Mini PC"],
            "Audio": ["Headphones", "Earbuds", "Bluetooth Speaker"],
            "Accessories": ["Charger", "USB Cable", "Power Bank"],
        },
        "brands": ["Samsung", "Apple", "Sony", "OnePlus", "Dell", "HP"],
        "features": ["Wireless", "Premium", "Smart", "Portable", "Advanced"],
        "materials": ["Aluminium", "Plastic", "Metal"],
        "min_price": 199,
        "max_price": 150000
    },

    "Beauty": {
        "subcategories": {
            "Skincare": ["Face Cream", "Moisturizer", "Face Wash"],
            "Haircare": ["Shampoo", "Hair Oil", "Conditioner"],
            "Makeup": ["Lipstick", "Foundation", "Mascara"],
        },
        "brands": ["Loreal", "Nivea", "Lakme", "Mamaearth", "Maybelline"],
        "features": ["Organic", "Natural", "Hydrating", "Premium", "Refreshing"],
        "materials": ["Herbal", "Natural", "Vitamin Enriched"],
        "min_price": 99,
        "max_price": 10000
    },

    "Kitchen": {
        "subcategories": {
            "Utensils": ["Cooking Spoon", "Knife Set", "Spatula"],
            "Cookware": ["Frying Pan", "Pressure Cooker", "Saucepan"],
            "Appliances": ["Mixer Grinder", "Toaster", "Air Fryer"],
        },
        "brands": ["Prestige", "Pigeon", "Hawkins", "Philips"],
        "features": ["Non-Stick", "Heavy Duty", "Compact", "Premium"],
        "materials": ["Stainless Steel", "Aluminium", "Ceramic"],
        "min_price": 49,
        "max_price": 30000
    },

    "Art & Craft": {
        "subcategories": {
            "Painting": ["Canvas", "Paint Brush", "Acrylic Paint"],
            "Drawing": ["Sketchbook", "Color Pencil", "Marker Set"],
            "Craft": ["Craft Paper", "Glue Gun", "DIY Kit"],
        },
        "brands": ["Faber Castell", "Camlin", "Staedtler", "DOMS"],
        "features": ["Professional", "Creative", "Beginner Friendly"],
        "materials": ["Wood", "Paper", "Canvas", "Acrylic"],
        "min_price": 20,
        "max_price": 15000
    },

    "Home & Living": {
        "subcategories": {
            "Furniture": ["Office Chair", "Study Table", "Bookshelf"],
            "Decor": ["Wall Clock", "Table Lamp", "Flower Vase"],
            "Storage": ["Storage Box", "Organizer", "Cabinet"],
        },
        "brands": ["IKEA", "Home Centre", "Wakefit", "Urban Ladder"],
        "features": ["Modern", "Minimalist", "Luxury", "Compact"],
        "materials": ["Wood", "Metal", "Plastic", "Glass"],
        "min_price": 99,
        "max_price": 100000
    }
}


def generate_product(product_id):
    category = random.choice(list(PRODUCT_DATA.keys()))
    data = PRODUCT_DATA[category]

    subcategory = random.choice(list(data["subcategories"].keys()))
    product_type = random.choice(data["subcategories"][subcategory])

    brand = random.choice(data["brands"])
    feature = random.choice(data["features"])
    material = random.choice(data["materials"])

    name = f"{brand} {feature} {material} {product_type}"

    description = (
        f"Discover the {name}. "
        f"A high-quality {product_type.lower()} designed for everyday use. "
        f"Part of our {subcategory} collection, combining "
        f"quality, durability and modern design."
    )

    return {
        "id": product_id,
        "name": name,
        "description": description,
        "category": category,
        "subcategory": subcategory,
        "brand": brand,
        "price": round(random.uniform(
            data["min_price"], data["max_price"]
        ), 2),
        "rating": round(random.uniform(1, 5), 1),
        "quantity": random.randint(0, 1000),
        "product_url": f"https://example.com/products/{product_id}",
        "currency": "INR"
    }


def generate_products(total_products=1_000_000, output_file=None):
    if output_file is None:
        output_file = Path(__file__).resolve().parent / "products.json"
    else:
        output_file = Path(output_file)

    with open(output_file, "w", encoding="utf-8") as file:
        file.write("[\n")

        for i in range(total_products):
            product = generate_product(i + 1)

            json.dump(product, file, ensure_ascii=False)

            if i < total_products - 1:
                file.write(",\n")

            if (i + 1) % 100_000 == 0:
                print(f"Generated {i + 1:,} products")

        file.write("\n]")

    print(f"\nCompleted! Generated {total_products:,} products.")
    print(f"File saved at: {output_file.resolve()}")


if __name__ == "__main__":
    generate_products(1_000_000)