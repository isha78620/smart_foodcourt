
import asyncio
import json
import re
import time
from collections import deque
from weakref import WeakKeyDictionary

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db_config import db


router = APIRouter(
    prefix="/api/ai-assistant",
    tags=["AI Food Assistant"]
)

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL_NAME = "llama3.2:1b"

MENU_PROJECTION = {
    "food_name": 1,
    "name": 1,
    "description": 1,
    "category": 1,
    "price": 1,
    "image": 1,
    "available": 1,
    "availability": 1,
    "customization": 1,
    "discount": 1,
    "ingredients": 1,
    "restaurant_id": 1,
}

MENU_CACHE_TTL_SECONDS = 30.0
_menu_cache = {"expires_at": 0.0, "items": []}

_loop_locks = WeakKeyDictionary()
_pending_request_ids = deque()
_request_seq = 0


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


# --------------------------------------------------
# 1. FOOD-RELATED MESSAGE DETECTION
# --------------------------------------------------

FOOD_KEYWORDS = [
    "food", "eat", "eating", "hungry", "meal", "breakfast",
    "lunch", "dinner", "snack", "snacks", "restaurant",
    "menu", "dish", "dishes", "cuisine", "order", "ordering",
    "pizza", "burger", "sandwich", "pasta", "biryani",
    "rice", "roti", "naan", "paneer", "chicken", "fish",
    "mutton", "fries", "tikka", "masala", "chole",
    "dessert", "sweet", "cake", "brownie", "ice cream",
    "drink", "drinks", "beverage", "juice", "lassi",
    "milkshake", "coffee", "tea", "soda", "cold drink",
    "spicy", "non spicy", "mild", "vegetarian", "non veg",
    "vegan", "healthy", "salad", "soup", "recommend",
    "recommendation", "suggest", "suggestion", "popular",
    "best food", "something to eat", "what should i eat",

    # Family meal requests
    "people", "person", "persons", "adults", "adult",
    "child", "children", "kid", "kids", "baby", "babies",
    "toddler", "infant", "family", "birthday",
    "anniversary", "celebration", "celebrating",
    "sharing", "shareable", "group meal"
]

NON_FOOD_KEYWORDS = [
    "clothes", "cloth", "jeans", "pants", "pant", "shirt",
    "tshirt", "t-shirt", "dress", "shoes", "sneakers",
    "fashion", "jacket", "trousers", "shorts", "skirt",
    "mobile", "phone", "laptop", "computer", "electronics",
    "furniture", "watch", "makeup", "cosmetics", "books",
    "school bag", "handbag", "car", "bike", "vehicle"
]


def is_food_related(message: str) -> bool:
    text = message.lower().strip()

    for word in NON_FOOD_KEYWORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", text):
            return False

    for word in FOOD_KEYWORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", text):
            return True

    return False


# --------------------------------------------------
# 2. CUSTOMER FOOD PREFERENCES
# --------------------------------------------------

def detect_preferences(message: str):
    message = message.lower().replace("-", " ")

    non_spicy = any(word in message for word in [
        "non spicy", "not spicy", "mild",
        "less spicy", "no spice"
    ])

    non_vegetarian = any(word in message for word in [
        "non vegetarian", "non veg",
        "chicken", "fish", "mutton", "prawn"
    ])

    vegetarian = (
        not non_vegetarian
        and (
            bool(re.search(r"\bveg\b", message))
            or any(word in message for word in [
                "vegetarian", "veg food", "pure veg",
                "vegetarian food", "non meat"
            ])
        )
    )

    return {
        "spicy": (
            not non_spicy
            and any(word in message for word in [
                "spicy", "hot food", "peri peri"
            ])
        ),
        "non_spicy": non_spicy,
        "dessert": any(word in message for word in [
            "dessert", "sweet", "ice cream", "chocolate",
            "brownie", "cake", "gulab jamun"
        ]),
        "drinks": any(word in message for word in [
            "cold drink", "cold drinks", "drink", "drinks",
            "beverage", "beverages", "juice", "soft drink",
            "lassi", "milkshake", "mojito"
        ]),
        "vegetarian": vegetarian,
        "non_vegetarian": non_vegetarian,
        "popular": any(word in message for word in [
            "popular", "best", "famous", "top rated"
        ])
    }


# --------------------------------------------------
# 3. BUDGET DETECTION
# --------------------------------------------------

def extract_budget(message: str):
    message = message.lower()

    patterns = [
        r"(?:under|below|less than|within|max(?:imum)?|budget(?: of)?|upto|up to)\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)",
        r"₹\s*(\d+(?:\.\d+)?)",
        r"(\d+(?:\.\d+)?)\s*(?:rupees|rs\.?)\b"
    ]

    for pattern in patterns:
        match = re.search(pattern, message)

        if match:
            return float(match.group(1))

    return None


# --------------------------------------------------
# 4. FAMILY SIZE AND CHILD AGE DETECTION
# --------------------------------------------------

def _number_value(value: str) -> int:
    numbers = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10
    }

    value = value.lower().strip()

    return int(value) if value.isdigit() else numbers.get(value, 0)



def extract_family_profile(message: str) -> dict:
    text = message.lower().replace("-", " ")

    number_pattern = (
        r"(one|two|three|four|five|six|seven|eight|nine|ten|\d+)"
    )

    adult_match = re.search(
        number_pattern + r"\s+adults?",
        text
    )

    # Supports: one child, 2 kids, one 7 year old child
    child_match = re.search(
        number_pattern + r"\s+(?:children|child|kids?|boys?|girls?)",
        text
    )

    # Supports: one 7 year old child
    age_child_match = re.search(
        r"(\d+)\s+years?\s+old\s+(?:child|kid|boy|girl)",
        text
    )

    total_match = re.search(
        r"(?:we are|there are|for|party of)\s+"
        + number_pattern
        + r"\s+(?:people|persons?|of us)",
        text
    )

    adult_count = (
        _number_value(adult_match.group(1))
        if adult_match else 0
    )

    child_count = (
        _number_value(child_match.group(1))
        if child_match else 0
    )

    if age_child_match and child_count == 0:
        child_count = 1

    total_count = (
        _number_value(total_match.group(1))
        if total_match else 0
    )

    if adult_count or child_count:
        people_count = adult_count + child_count
        if total_count:
            people_count = max(people_count, total_count)
    elif total_count:
        people_count = total_count
    else:
        people_count = 1

    month_match = re.search(
        r"(\d+)\s*months?\s*(?:old)?",
        text
    )

    year_match = re.search(
        r"(\d+)\s*years?\s*(?:old)?",
        text
    )

    if month_match:
        age_months = int(month_match.group(1))
    elif year_match:
        age_months = int(year_match.group(1)) * 12
    else:
        age_months = None

    baby_requested = any(
        word in text
        for word in ["baby", "infant", "toddler"]
    )

    child_requested = (
        baby_requested
        or child_count > 0
        or age_child_match is not None
        or any(
            word in text
            for word in ["child", "children", "kid", "kids"]
        )
    )

    occasion = None

    if "birthday" in text:
        occasion = "birthday"
    elif "anniversary" in text:
        occasion = "anniversary"
    elif any(
        word in text
        for word in ["celebration", "celebrating", "party"]
    ):
        occasion = "celebration"

    return {
        "people_count": max(1, min(people_count, 20)),
        "adult_count": adult_count,
        "child_count": child_count,
        "child_requested": child_requested,
        "baby_requested": baby_requested,
        "baby_age_months": age_months,
        "occasion": occasion,
        "sharing": any(
            word in text
            for word in ["share", "sharing", "shareable"]
        )
    }

def extract_people_count(message: str):
    return extract_family_profile(message)["people_count"]


def build_family_reply(profile: dict) -> str:
    people = profile["people_count"]
    parts = []

    if profile["adult_count"]:
        parts.append(f'{profile["adult_count"]} adult(s)')

    if profile["child_count"]:
        parts.append(f'{profile["child_count"]} child/children')

    if not parts and people > 1:
        parts.append(f'{people} people')

    if profile["occasion"]:
        return (
            f"Let's plan a lovely {profile['occasion']} meal! "
            "I'll look for suitable food and dessert options "
            "from our available restaurant menu."
        )

    if profile["sharing"]:
        return (
            f"Here are some options you can consider sharing "
            f"among {people} people. Please check serving sizes "
            "with the restaurant before ordering."
        )

    if parts:
        return (
            "I'll help plan a meal for "
            + " and ".join(parts)
            + ". Here are some options from our available menu. "
            "For your child, consider mild options and confirm "
            "ingredients and spice levels with the restaurant."
        )

    return ""


# --------------------------------------------------
# 5. FOOD CLASSIFICATION HELPERS
# --------------------------------------------------

def is_dessert(food):
    name = str(
        food.get("name") or ""
    ).lower()

    category = str(
        food.get("category") or ""
    ).lower()

    dessert_keywords = [
        "brownie", "cake", "ice cream", "gulab jamun",
        "rasgulla", "kheer", "pudding", "pastry",
        "chocolate", "dessert", "sweet"
    ]

    return (
        category in ["dessert", "desserts"]
        or any(word in name for word in dessert_keywords)
    )


def is_drink(food):
    name = str(
        food.get("name") or food.get("food_name") or ""
    ).lower().strip()

    category = str(
        food.get("category") or ""
    ).lower().strip()

    drink_categories = [
        "drink", "drinks",
        "beverage", "beverages",
        "cold drink", "cold drinks"
    ]

    drink_keywords = [
        "juice", "coke", "coca cola", "pepsi",
        "sprite", "limca", "lemonade", "lassi",
        "milkshake", "mojito", "iced tea",
        "water", "soda", "coffee", "tea"
    ]

    non_drink_keywords = [
        "burger", "pizza", "sandwich", "biryani",
        "paneer", "fries", "pasta", "chole",
        "brownie", "cake", "dessert"
    ]

    if any(word in name for word in non_drink_keywords):
        return False

    return (
        category in drink_categories
        or any(word in name for word in drink_keywords)
    )


def is_spicy(food):
    description = str(
        food.get("description") or ""
    ).lower()

    name = str(
        food.get("name") or ""
    ).lower()

    spice_level = str(
        food.get("spice_level") or ""
    ).lower().strip()

    if is_drink(food) or is_dessert(food):
        return False

    if spice_level in ["medium", "high", "spicy", "hot"]:
        return True

    if spice_level in ["low", "mild", "none"]:
        return False

    spicy_keywords = [
        "spicy", "peri peri", "chilli", "chili",
        "schezwan", "vindaloo", "hot and spicy",
        "spiced", "masala", "tikka"
    ]

    return any(
        word in name or word in description
        for word in spicy_keywords
    )


def is_explicitly_mild(food):
    description = str(food.get("description") or "").lower()
    name = str(food.get("name") or "").lower()
    spice_level = str(food.get("spice_level") or "").lower().strip()

    mild_keywords = ["mild", "non spicy", "not spicy", "less spicy"]

    return (
        spice_level in ["low", "mild", "none"]
        or any(
            keyword in name or keyword in description
            for keyword in mild_keywords
        )
    )

def is_vegetarian(food):
    food_type = str(
        food.get("food_type") or ""
    ).lower().strip()

    if food_type in ["veg", "vegetarian"]:
        return True

    if food_type in [
        "non veg",
        "non-veg",
        "non vegetarian",
        "non-vegetarian"
    ]:
        return False

    category = str(
        food.get("category") or ""
    ).lower()

    name = str(
        food.get("name") or ""
    ).lower()

    description = str(
        food.get("description") or ""
    ).lower()

    non_veg_keywords = [
        "chicken", "mutton", "fish", "egg",
        "prawn", "shrimp", "meat", "non veg",
        "non-veg"
    ]

    if category in [
        "non veg",
        "non-veg",
        "non vegetarian",
        "non-vegetarian"
    ]:
        return False

    return (
        not any(
            word in name or word in description
            for word in non_veg_keywords
        )
        and food_type in ["veg", "vegetarian"]
    )


def get_food_price(food):
    try:
        return float(food.get("price"))
    except (TypeError, ValueError):
        return None


# --------------------------------------------------
# 6. MENU AND RESTAURANT DATABASE FUNCTIONS
# --------------------------------------------------

def _get_loop_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()

    lock = _loop_locks.get(loop)

    if lock is None:
        lock = asyncio.Lock()
        _loop_locks[loop] = lock

    return lock


def _fetch_projected_foods_sync() -> list[dict]:
    return list(
        db.foods.find({}, MENU_PROJECTION)
    )


def _fetch_projected_restaurants_sync() -> list[dict]:
    return list(
        db.restaurants.find(
            {},
            {
                "restaurantName": 1,
                "address": 1,
                "status": 1,
            }
        )
    )


def _normalise_ingredients(value):
    if isinstance(value, list):
        return [
            str(item).strip()
            for item in value
            if item is not None and str(item).strip()
        ]

    if isinstance(value, str):
        return value.strip()

    return []


async def _load_available_menu() -> tuple[list[dict], bool]:
    now = time.monotonic()

    if now < _menu_cache["expires_at"]:
        return _menu_cache["items"], True

    foods, restaurants = await asyncio.gather(
        asyncio.to_thread(_fetch_projected_foods_sync),
        asyncio.to_thread(_fetch_projected_restaurants_sync),
    )

    if not foods:
        _menu_cache["items"] = []
        _menu_cache["expires_at"] = now + MENU_CACHE_TTL_SECONDS
        return [], False

    restaurant_map = {
        str(restaurant["_id"]): restaurant
        for restaurant in restaurants
    }

    menu = []

    for food in foods:
        name = food.get("food_name") or food.get("name")

        if not name:
            continue

        if food.get("available") is False:
            continue

        if food.get("availability") is False:
            continue

        customization = food.get("customization") or {}
        discount = food.get("discount") or {}

        restaurant = restaurant_map.get(
            str(food.get("restaurant_id") or "")
        )

        if not restaurant:
            continue

        if str(
            restaurant.get("status", "")
        ).lower() != "active":
            continue

        menu.append({
            "id": str(food["_id"]),
            "name": name,
            "description": food.get("description") or "",
            "category": food.get("category") or "",
            "price": food.get("price"),
            "image": food.get("image") or None,
            "ingredients": _normalise_ingredients(
                food.get("ingredients")
            ),
            "food_type": customization.get("food_type") or "",
            "spice_level": customization.get("spice_level") or "",
            "serving_size": customization.get("serving_size") or "",
            "discount": {
                "enabled": bool(discount.get("enabled", False)),
                "percentage": discount.get("percentage", 0),
            },
            "restaurant_id": str(
                food.get("restaurant_id") or ""
            ),
            "restaurant_name": restaurant.get("restaurantName") or "",
            "restaurant_address": restaurant.get("address") or "",
        })

    _menu_cache["items"] = menu
    _menu_cache["expires_at"] = now + MENU_CACHE_TTL_SECONDS

    return menu, True


# --------------------------------------------------
# 7. DETERMINISTIC MENU MATCHING
# --------------------------------------------------

def _score_menu_fallback(
    customer_message: str,
    menu: list[dict],
    budget: float | None
) -> dict:

    tokens = {
        token for token in re.findall(
            r"[a-z0-9]+",
            customer_message.lower()
        )
        if len(token) >= 3 and token not in {
            "the", "and", "for", "with", "want", "eat",
            "food", "something", "under", "below", "less",
            "than", "please", "give", "show", "suggest",
            "recommend", "need", "some", "have", "can",
            "people", "person", "adults", "adult",
            "children", "child", "kids", "kid", "baby",
            "family", "dinner", "lunch", "breakfast",
            "birthday", "celebration", "sharing"
        }
    }

    scored = []

    for food in menu:
        price = get_food_price(food)

        if budget is not None and (
            price is None or price > budget
        ):
            continue

        haystack = " ".join([
            str(food.get("name") or ""),
            str(food.get("category") or ""),
            str(food.get("description") or ""),
        ]).lower()

        score = sum(
            3 if token in str(food.get("name") or "").lower() else 1
            for token in tokens
            if token in haystack
        )

        scored.append((score, food))

    scored.sort(
        key=lambda pair: (
            -pair[0],
            get_food_price(pair[1]) or 0.0
        )
    )

    matched = [
        food for score, food in scored
        if score > 0
    ]

    chosen = (
        matched[:6]
        if matched
        else [food for _, food in scored[:5]]
    )

    return {
        "reply": "Here are some great picks from our Smart FoodCourt menu!",
        "recommended_ids": [
            food["id"] for food in chosen
        ],
    }


# --------------------------------------------------
# 8. OLLAMA AI REQUEST
# --------------------------------------------------

async def _query_ollama_or_fallback(
    prompt: str,
    customer_message: str,
    menu: list[dict],
    budget: float | None,
) -> dict:

    try:
        timeout = httpx.Timeout(
            25.0,
            connect=2.5
        )

        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                OLLAMA_URL,
                json={
                    "model": MODEL_NAME,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                }
            )

            response.raise_for_status()
            ai_result = response.json()

        parsed = json.loads(ai_result["response"])

        if isinstance(parsed, dict):
            return parsed

    except (
        httpx.RequestError,
        httpx.HTTPStatusError,
        ValueError,
        KeyError
    ) as error:
        print("Ollama fallback engaged:", error)

    return _score_menu_fallback(
        customer_message,
        menu,
        budget
    )


# --------------------------------------------------
# 9. MAIN AI CHAT ENDPOINT
# --------------------------------------------------

@router.post("/chat")
async def chat_with_food_assistant(request: ChatRequest):
    global _request_seq

    customer_message = request.message.strip()

    if not customer_message:
        raise HTTPException(
            status_code=400,
            detail="Please enter your food preference."
        )

    if not is_food_related(customer_message):
        return {
            "reply": (
                "I'm your Smart FoodCourt AI assistant. "
                "I can help you discover delicious food, "
                "plan family meals, find mild food options, "
                "suggest desserts and drinks, and explore "
                "our available restaurant menu. "
                "What would you like to eat today?"
            ),
            "recommendations": [],
            "budget": None,
            "people_count": 1
        }

    _request_seq += 1
    ticket = _request_seq
    _pending_request_ids.append(ticket)

    lock = _get_loop_lock()

    try:
        async with lock:

            if ticket in _pending_request_ids:
                _pending_request_ids.remove(ticket)

            menu, had_foods = await _load_available_menu()

            if not had_foods:
                return {
                    "reply": "Sorry, there are no food items available right now.",
                    "recommendations": [],
                    "budget": None,
                    "people_count": 1
                }

            if not menu:
                return {
                    "reply": "No available food items were found.",
                    "recommendations": [],
                    "budget": None,
                    "people_count": 1
                }

            family_profile = extract_family_profile(
                customer_message
            )

            budget = extract_budget(customer_message)
            people_count = family_profile["people_count"]

            # Baby recommendations require verified food data.
            if family_profile["baby_requested"]:
                baby_age = family_profile["baby_age_months"]

                if baby_age is None:
                    return {
                        "reply": (
                            "I'd be happy to help! ❤️ "
                            "How old is your baby? Please tell me "
                            "the age in months or years. Baby food "
                            "recommendations depend on age, feeding "
                            "stage and allergies."
                        ),
                        "recommendations": [],
                        "budget": budget,
                        "people_count": people_count
                    }

                if baby_age < 24:
                    return {
                        "reply": (
                            f"Thanks for telling me your baby's age "
                            f"({baby_age} months). ❤️ Our restaurant "
                            "menu doesn't currently contain verified "
                            "baby-safe food or feeding information, "
                            "so I don't want to recommend an ordinary "
                            "restaurant dish as suitable for your baby. "
                            "Please follow your pediatrician's feeding "
                            "guidance. I can suggest regular meals for "
                            "the other family members."
                        ),
                        "recommendations": [],
                        "budget": budget,
                        "people_count": people_count
                    }

            preferences = detect_preferences(
                customer_message
            )

            # For child requests, prefer non-spicy menu items.
            if family_profile["child_requested"]:
                preferences["non_spicy"] = True
                preferences["spicy"] = False

            # Only lightweight menu information goes to Ollama.
            ai_menu = [
                {
                    "id": food["id"],
                    "name": food["name"],
                    "description": food["description"],
                    "category": food["category"],
                    "price": food["price"],
                    "food_type": food["food_type"],
                    "spice_level": food["spice_level"],
                    "serving_size": food["serving_size"],
                }
                for food in menu
            ]

            prompt = f"""
You are the Smart FoodCourt AI food assistant.

Customer message:
{customer_message}

Family information:
{json.dumps(family_profile, ensure_ascii=False)}

Customer preferences:
{json.dumps(preferences, ensure_ascii=False)}

Budget:
{budget}

Available MongoDB food menu:
{json.dumps(ai_menu, ensure_ascii=False)}

Instructions:
1. Recommend only items from the provided menu.
2. Never invent food names or prices.
3. Respect customer preferences and budget.
4. Consider all parts of the customer's request.
5. Return valid JSON only.
6. Understand family size, adults, children and meal-sharing requests.
7. Never invent serving sizes or claim that one item feeds a specific number of people.
8. For children, prefer explicitly mild food options when the menu provides that information.
9. Never claim a dish is allergy-safe or baby-safe without verified menu data.
10. For birthdays and celebrations, suggest suitable food and dessert combinations.
11. Return actual menu IDs only.
12. Do not claim that popularity is based on sales data unless sales data is provided.

Expected JSON:
{{
    "reply": "Friendly response",
    "recommended_ids": ["actual_menu_id"]
}}
"""

            result = await _query_ollama_or_fallback(
                prompt,
                customer_message,
                menu,
                budget,
            )

            recommended_ids = result.get(
                "recommended_ids",
                []
            )

            if not isinstance(recommended_ids, list):
                recommended_ids = []

            recommended_foods = []

            has_special_preference = any([
                preferences["spicy"],
                preferences["non_spicy"],
                preferences["dessert"],
                preferences["drinks"],
                preferences["vegetarian"],
                preferences["non_vegetarian"]
            ])

            if preferences["drinks"]:
                recommended_foods = [
                    food for food in menu
                    if is_drink(food)
                ]

            elif has_special_preference:
                candidates = list(menu)

                if preferences["dessert"]:
                    candidates = [
                        food for food in candidates
                        if is_dessert(food)
                    ]

                if preferences["spicy"]:
                    candidates = [
                        food for food in candidates
                        if is_spicy(food)
                    ]

                elif preferences["non_spicy"]:
                    candidates = [
                        food for food in candidates
                        if (
                            is_explicitly_mild(food)
                            if family_profile["child_requested"]
                            else (
                                not is_spicy(food)
                                and not is_dessert(food)
                                and not is_drink(food)
                            )
                        )
                    ]

                if preferences["vegetarian"]:
                    candidates = [
                        food for food in candidates
                        if is_vegetarian(food)
                        and not is_drink(food)
                    ]

                elif preferences["non_vegetarian"]:
                    candidates = [
                        food for food in candidates
                        if not is_vegetarian(food)
                        and not is_drink(food)
                    ]

                recommended_foods = candidates

            else:
                recommended_foods = [
                    food for food in menu
                    if food["id"] in recommended_ids
                ]

            # Apply budget.
            if budget is not None:
                recommended_foods = [
                    food for food in recommended_foods
                    if get_food_price(food) is not None
                    and get_food_price(food) <= budget
                ]

            # Remove duplicate food names.
            unique_foods = {}

            for food in recommended_foods:
                normalized_name = re.sub(
                    r"\s+",
                    " ",
                    food["name"].strip().lower()
                )

                if normalized_name not in unique_foods:
                    unique_foods[normalized_name] = food

            recommended_foods = list(
                unique_foods.values()
            )

            # Build conversational response.
            preference_names = []

            if preferences["spicy"]:
                preference_names.append("spicy food")

            if preferences["non_spicy"]:
                preference_names.append("mild or non-spicy food")

            if preferences["dessert"]:
                preference_names.append("desserts")

            if preferences["drinks"]:
                preference_names.append("cold drinks")

            if preferences["vegetarian"]:
                preference_names.append("vegetarian food")

            if preferences["non_vegetarian"]:
                preference_names.append("non-vegetarian food")

            if preferences["popular"]:
                preference_names.append("popular food options")

            if budget is not None:
                preference_names.append(
                    f"within ₹{budget:g} per item"
                )

            if people_count > 1:
                preference_names.append(
                    f"for {people_count} people"
                )

            family_reply = build_family_reply(
                family_profile
            )

            if recommended_foods:
                if family_reply:
                    reply = family_reply

                elif preference_names:
                    reply = (
                        "Here are some recommendations for "
                        + ", ".join(preference_names)
                        + " from our Smart FoodCourt menu!"
                    )

                else:
                    reply = result.get(
                        "reply",
                        "Here are some recommendations from our menu!"
                    )

            else:
                if family_reply:
                    reply = (
                        family_reply
                        + " However, I couldn't find matching "
                        "available items right now. Please try "
                        "another preference."
                    )
                else:
                    reply = (
                        "Sorry, I couldn't find suitable available food "
                        "matching your requirements. Try changing your "
                        "preferences or budget."
                    )

            return {
                "reply": reply,
                "recommendations": recommended_foods,
                "budget": budget,
                "people_count": people_count
            }

    except HTTPException:
        raise

    except Exception as error:
        print("AI Assistant Error:", error)

        raise HTTPException(
            status_code=500,
            detail="Something went wrong with the AI assistant."
        )

    finally:
        if ticket in _pending_request_ids:
            _pending_request_ids.remove(ticket)
