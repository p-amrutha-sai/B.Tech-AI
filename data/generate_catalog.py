"""Generate the synthetic catalog fixture with 40 distinct products and Indian state delivery."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from recsys.models import INDIAN_STATES, REGIONAL_HUB_STATES  # noqa: E402

categories = ["books", "tech", "home", "sports"]
names = {
    "books": [
        ["Dotted Bullet Journal", "1000-Piece Landscape Puzzle"],
        ["Modern Poetry Paperback", "Fountain Pen & Sketchbook"],
        ["Weekly Goal Planner", "Startup & Strategy Book Bundle"],
        ["World Literature Collection", "Monochrome Jigsaw Puzzle"],
        ["Hardcover Classic Anthology", "Wooden Strategy Chess Set"],
    ],
    "tech": [
        ["Architect LED Desk Lamp", "Compact Mechanical Keyboard"],
        ["True Wireless Earbuds", "Smart Fitness Watch"],
        ["Studio Over-Ear Headphones", "Backlit Tactile Keypad"],
        ["Portable Bluetooth Speaker", "Ergonomic Wireless Mouse"],
        ["Desktop Monitor & Dock Kit", "Noise-Canceling Headset"],
    ],
    "home": [
        ["Matte Desk Organizer Caddy", "Insulated Teal Water Bottle"],
        ["Handcrafted Herbal Tea Cup", "Artisan Clay Candle Dish"],
        ["Woven Seagrass Plant Basket", "Glass Pour-Over Coffee Set"],
        ["Warm Ambient Bedside Lamp", "Cotton Down Throw Pillows"],
        ["Hardwood Kitchen Cutting Board", "Hand-Painted Ceramic Jars"],
    ],
    "sports": [
        ["Resistance Band & Dumbbell Kit", "Non-Slip Studio Yoga Mat"],
        ["Cast-Iron Kettlebell Set", "Olympic Strength Barbell"],
        ["Pro Felt Tennis Balls", "Lightweight Road Running Shoes"],
        ["Outdoor Court Basketball Hoop", "Matte Sports Hydration Flask"],
        ["Cushioned Travel Pilates Mat", "Weighted Conditioning Battle Ropes"],
    ],
}
shopper_names = ["Aarav", "Diya", "Rohan", "Meera", "Kabir", "Ananya"]
shopper_states = ["Delhi", "Telangana", "Maharashtra", "Karnataka", "Gujarat", "Tamil Nadu"]
merchant_names = [
    "Beacon Bazaar",
    "Northstar Goods",
    "Crestline Supply",
    "Harbor Craft",
    "Summit Depot",
]

items = []
for merchant in range(5):
    for category_index, category in enumerate(categories):
        for variant in range(2):
            price = [8, 28, 14, 18][category_index] + 4 * variant + 2 * merchant
            items.append(
                {
                    "id": f"i{merchant}{category_index}{variant}",
                    "name": names[category][merchant][variant],
                    "category": category,
                    "merchant": f"m{merchant}",
                    "price": float(price),
                    "stock": 80,
                    "regions": list(INDIAN_STATES) if merchant != 4 else list(REGIONAL_HUB_STATES),
                    "popularity": 120 if merchant == 0 else 5 + merchant * 2 + variant,
                    "claimed_quality": 0.85 if merchant != 3 else 0.98,
                }
            )

users = [
    {
        "id": f"u{n}",
        "name": shopper_names[n],
        "budget": [32, 45, 65, 85, 24, 40][n],
        "region": shopper_states[n],
        "declared_category": categories[n % 4],
        "allowed_categories": ["books", "home"] if n == 4 else [],
    }
    for n in range(6)
]

data = {
    "categories": categories,
    "related_categories": [["books", "tech"], ["tech", "home"], ["home", "sports"], ["sports", "books"]],
    "merchants": [{"id": f"m{n}", "name": merchant_names[n]} for n in range(5)],
    "items": items,
    "users": users,
}
Path(__file__).with_name("catalog.json").write_text(json.dumps(data, indent=2) + "\n")
