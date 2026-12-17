
# import time
# from typing import Optional

# from fastapi import APIRouter, HTTPException, Query
# from app.db_config import db
# from app.models.restaurant.food import FoodCreate
# from app.routes.restaurant.restaurant import _run_in_auth_queue
# from bson import ObjectId


# router = APIRouter(
#     prefix="/api/restaurants",
#     tags=["Food"]
# )

# foods_collection = db["foods"]
# _foods_lite_cache: dict[tuple[str, int, int], tuple[float, dict]] = {}
# FOODS_CACHE_TTL_SECONDS = 10.0


# def invalidate_restaurant_foods_cache(restaurant_id: Optional[str] = None) -> None:
#     if restaurant_id:
#         keys = [k for k in _foods_lite_cache if k[0] == restaurant_id]
#         for key in keys:
#             _foods_lite_cache.pop(key, None)
#     else:
#         _foods_lite_cache.clear()


# def _apply_food_defaults(food: dict) -> dict:
#     food["_id"] = str(food["_id"])
#     food.setdefault("food_type", "")
#     food.setdefault("customization", {})
#     food.setdefault("preparation_time", 15)
#     food.setdefault("ingredients", [])
#     food.setdefault("images", [])
#     food.setdefault("available", True)
#     food.setdefault("is_todays_special", False)
#     food.setdefault("is_bestseller", False)
#     food.setdefault("is_chef_special", False)
#     food.setdefault("is_restaurant_special", False)
#     food.setdefault(
#         "discount",
#         {
#             "enabled": False,
#             "percentage": 0,
#             "start_date": "",
#             "end_date": ""
#         }
#     )
#     return food


# # Add Food
# @router.post("/{restaurant_id}/foods")
# async def add_food(restaurant_id: str, data: FoodCreate):

#     try:
#         restaurant_object_id = ObjectId(restaurant_id)
#     except Exception:
#         raise HTTPException(
#             status_code=400,
#             detail="Invalid restaurant ID"
#         )

#     restaurant = await _run_in_auth_queue(
#         db["restaurants"].find_one,
#         {"_id": restaurant_object_id},
#         {"_id": 1},
#     )

#     if not restaurant:
#         raise HTTPException(
#             status_code=404,
#             detail="Restaurant not found"
#         )

#     food = data.dict()

#     # Validate food images
#     if len(food.get("images", [])) > 4:
#         raise HTTPException(
#             status_code=400,
#             detail="Maximum 4 images allowed"
#         )

#     # Keep first image as main image
#     if food.get("images"):
#         food["image"] = food["images"][0]

#     food["restaurant_id"] = restaurant_id

#     result = await _run_in_auth_queue(foods_collection.insert_one, food)
#     invalidate_restaurant_foods_cache(restaurant_id)

#     return {
#         "message": "Food added successfully",
#         "food_id": str(result.inserted_id),
#         "food_name": data.food_name
#     }


# def _fetch_lite_foods_sync(restaurant_id: str, skip: int, limit: Optional[int]) -> dict:
#     query = {"restaurant_id": restaurant_id}
#     total_all = foods_collection.count_documents(query)

#     if hasattr(foods_collection, "aggregate"):
#         pipeline: list[dict] = [
#             {"$match": query},
#             {
#                 "$project": {
#                     "restaurant_id": 1,
#                     "food_name": 1,
#                     "name": 1,
#                     "food_type": 1,
#                     "category": 1,
#                     "description": 1,
#                     "price": 1,
#                     "available": 1,
#                     "preparation_time": 1,
#                     "ingredients": 1,
#                     "customization": 1,
#                     "is_todays_special": 1,
#                     "is_bestseller": 1,
#                     "is_chef_special": 1,
#                     "is_restaurant_special": 1,
#                     "discount": 1,
#                     "has_image": {
#                         "$or": [
#                             {"$gt": [{"$strLenCP": {"$ifNull": ["$image", ""]}}, 0]},
#                             {"$gt": [{"$size": {"$ifNull": ["$images", []]}}, 0]},
#                         ]
#                     },
#                     "external_image": {
#                         "$let": {
#                             "vars": {"raw": {"$ifNull": ["$image", ""]}},
#                             "in": {
#                                 "$cond": [
#                                     {"$regexMatch": {"input": "$$raw", "regex": "^(https?://|/static/)"}},
#                                     "$$raw",
#                                     None,
#                                 ]
#                             },
#                         }
#                     },
#                 }
#             },
#             {"$skip": skip},
#         ]
#         if limit is not None:
#             pipeline.append({"$limit": limit})
#         raw_foods = list(foods_collection.aggregate(pipeline))
#     else:
#         cursor = foods_collection.find(query, {"image": 0, "images": 0}).skip(skip)
#         if limit is not None:
#             cursor = cursor.limit(limit)
#         raw_foods = list(cursor)

#     foods = []
#     for food in raw_foods:
#         food_id = str(food["_id"])
#         external = food.pop("external_image", None)
#         has_image = food.pop("has_image", True)
#         resolved_image = external or (f"/api/foods/{food_id}/image" if has_image else "")
#         food["image"] = resolved_image
#         food["images"] = [resolved_image] if resolved_image else []
#         foods.append(_apply_food_defaults(food))

#     return {
#         "foods": foods,
#         "total": total_all,
#         "has_more": (skip + len(foods)) < total_all,
#     }


# def _fetch_full_foods_sync(restaurant_id: str) -> list[dict]:
#     foods = list(foods_collection.find({"restaurant_id": restaurant_id}))
#     return [_apply_food_defaults(food) for food in foods]


# # Get All Foods
# @router.get("/{restaurant_id}/foods")
# async def get_foods(
#     restaurant_id: str,
#     lite: bool = Query(False),
#     skip: int = Query(0, ge=0),
#     limit: Optional[int] = Query(None, ge=1, le=200),
# ):

#     try:
#         restaurant_object_id = ObjectId(restaurant_id)
#     except Exception:
#         raise HTTPException(
#             status_code=400,
#             detail="Invalid restaurant ID"
#         )

#     cache_key = (restaurant_id, skip, limit or 0)
#     if lite:
#         cached = _foods_lite_cache.get(cache_key)
#         if cached and time.monotonic() < cached[0]:
#             return cached[1]

#     restaurant = await _run_in_auth_queue(
#         db["restaurants"].find_one,
#         {"_id": restaurant_object_id},
#         {"_id": 1},
#     )

#     if not restaurant:
#         raise HTTPException(
#             status_code=404,
#             detail="Restaurant not found"
#         )

#     if lite:
#         payload = await _run_in_auth_queue(
#             _fetch_lite_foods_sync,
#             restaurant_id,
#             skip,
#             limit,
#         )
#         _foods_lite_cache[cache_key] = (
#             time.monotonic() + FOODS_CACHE_TTL_SECONDS,
#             payload,
#         )
#         return payload

#     return await _run_in_auth_queue(_fetch_full_foods_sync, restaurant_id)


# @router.get("/foods/{food_id}")
# async def get_single_food(food_id: str):
#     if not ObjectId.is_valid(food_id):
#         raise HTTPException(status_code=400, detail="Invalid food ID")

#     food = await _run_in_auth_queue(
#         foods_collection.find_one,
#         {"_id": ObjectId(food_id)},
#     )
#     if not food:
#         raise HTTPException(status_code=404, detail="Food not found")
#     return _apply_food_defaults(food)


# # Update Food
# @router.put("/foods/{food_id}")
# async def update_food(food_id: str, data: FoodCreate):

#     try:
#         food_object_id = ObjectId(food_id)
#     except Exception:
#         raise HTTPException(
#             status_code=400,
#             detail="Invalid food ID"
#         )

#     existing_food = await _run_in_auth_queue(
#         foods_collection.find_one,
#         {"_id": food_object_id},
#     )

#     if not existing_food:
#         raise HTTPException(
#             status_code=404,
#             detail="Food not found"
#         )

#     updated_food = data.dict()

#     # Validate food images
#     if len(updated_food.get("images", [])) > 4:
#         raise HTTPException(
#             status_code=400,
#             detail="Maximum 4 images allowed"
#         )

#     # Preserve existing stored base64 images if client only echoes lite /api/foods/... URL
#     incoming_images = updated_food.get("images") or []
#     if any(str(img).startswith("/api/foods/") for img in incoming_images):
#         updated_food["images"] = existing_food.get("images", [])
#         updated_food["image"] = existing_food.get("image", "")
#     elif incoming_images:
#         updated_food["image"] = incoming_images[0]

#     # Preserve restaurant ID
#     updated_food["restaurant_id"] = existing_food["restaurant_id"]

#     await _run_in_auth_queue(
#         foods_collection.update_one,
#         {"_id": food_object_id},
#         {"$set": updated_food},
#     )
#     invalidate_restaurant_foods_cache(str(existing_food.get("restaurant_id", "")))

#     return {
#         "message": "Food updated successfully",
#         "food_id": food_id
#     }


# # Delete Food
# @router.delete("/foods/{food_id}")
# async def delete_food(food_id: str):

#     try:
#         food_object_id = ObjectId(food_id)
#     except Exception:
#         raise HTTPException(
#             status_code=400,
#             detail="Invalid food ID"
#         )

#     existing_food = await _run_in_auth_queue(
#         foods_collection.find_one,
#         {"_id": food_object_id},
#         {"_id": 1, "restaurant_id": 1},
#     )

#     if not existing_food:
#         raise HTTPException(
#             status_code=404,
#             detail="Food not found"
#         )

#     result = await _run_in_auth_queue(
#         foods_collection.delete_one,
#         {"_id": food_object_id},
#     )

#     if result.deleted_count == 0:
#         raise HTTPException(
#             status_code=500,
#             detail="Unable to delete food"
#         )

#     invalidate_restaurant_foods_cache(str(existing_food.get("restaurant_id", "")))

#     return {
#         "message": "Food deleted successfully",
#         "food_id": food_id
#     }


import time
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query

from app.db_config import db
from app.models.restaurant.food import FoodCreate
from app.routes.restaurant.restaurant import _run_in_auth_queue
from app.restaurant_security import (
    get_approved_restaurant,
    verify_restaurant_path,
)


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Food"]
)

foods_collection = db["foods"]

_foods_lite_cache: dict[
    tuple[str, int, int],
    tuple[float, dict]
] = {}

FOODS_CACHE_TTL_SECONDS = 10.0


# ==========================================================
# CACHE
# ==========================================================

def invalidate_restaurant_foods_cache(
    restaurant_id: Optional[str] = None
) -> None:

    if restaurant_id:
        keys = [
            key for key in _foods_lite_cache
            if key[0] == restaurant_id
        ]

        for key in keys:
            _foods_lite_cache.pop(key, None)

    else:
        _foods_lite_cache.clear()


# ==========================================================
# FOOD DEFAULTS
# ==========================================================

def _apply_food_defaults(food: dict) -> dict:

    food["_id"] = str(food["_id"])

    food.setdefault("food_type", "")
    food.setdefault("customization", {})
    food.setdefault("preparation_time", 15)
    food.setdefault("ingredients", [])
    food.setdefault("images", [])
    food.setdefault("available", True)
    food.setdefault("is_todays_special", False)
    food.setdefault("is_bestseller", False)
    food.setdefault("is_chef_special", False)
    food.setdefault("is_restaurant_special", False)

    food.setdefault(
        "discount",
        {
            "enabled": False,
            "percentage": 0,
            "start_date": "",
            "end_date": ""
        }
    )

    return food


# ==========================================================
# ADD FOOD
# ==========================================================

@router.post("/{restaurant_id}/foods")
async def add_food(
    restaurant_id: str,
    data: FoodCreate,
    restaurant: dict = Depends(verify_restaurant_path)
):

    food = data.dict()

    if len(food.get("images", [])) > 4:
        raise HTTPException(
            status_code=400,
            detail="Maximum 4 images allowed"
        )

    if food.get("images"):
        food["image"] = food["images"][0]

    food["restaurant_id"] = restaurant_id

    result = await _run_in_auth_queue(
        foods_collection.insert_one,
        food
    )

    invalidate_restaurant_foods_cache(restaurant_id)

    return {
        "message": "Food added successfully",
        "food_id": str(result.inserted_id),
        "food_name": data.food_name
    }


# ==========================================================
# FETCH LITE FOODS
# ==========================================================

def _fetch_lite_foods_sync(
    restaurant_id: str,
    skip: int,
    limit: Optional[int]
) -> dict:

    query = {"restaurant_id": restaurant_id}

    total_all = foods_collection.count_documents(query)

    if hasattr(foods_collection, "aggregate"):

        pipeline: list[dict] = [
            {"$match": query},
            {
                "$project": {
                    "restaurant_id": 1,
                    "food_name": 1,
                    "name": 1,
                    "food_type": 1,
                    "category": 1,
                    "description": 1,
                    "price": 1,
                    "available": 1,
                    "preparation_time": 1,
                    "ingredients": 1,
                    "customization": 1,
                    "is_todays_special": 1,
                    "is_bestseller": 1,
                    "is_chef_special": 1,
                    "is_restaurant_special": 1,
                    "discount": 1,
                    "has_image": {
                        "$or": [
                            {
                                "$gt": [
                                    {
                                        "$strLenCP": {
                                            "$ifNull": ["$image", ""]
                                        }
                                    },
                                    0
                                ]
                            },
                            {
                                "$gt": [
                                    {
                                        "$size": {
                                            "$ifNull": ["$images", []]
                                        }
                                    },
                                    0
                                ]
                            }
                        ]
                    },
                    "external_image": {
                        "$let": {
                            "vars": {
                                "raw": {
                                    "$ifNull": ["$image", ""]
                                }
                            },
                            "in": {
                                "$cond": [
                                    {
                                        "$regexMatch": {
                                            "input": "$$raw",
                                            "regex": "^(https?://|/static/)"
                                        }
                                    },
                                    "$$raw",
                                    None
                                ]
                            }
                        }
                    }
                }
            },
            {"$skip": skip}
        ]

        if limit is not None:
            pipeline.append({"$limit": limit})

        raw_foods = list(
            foods_collection.aggregate(pipeline)
        )

    else:

        cursor = foods_collection.find(
            query,
            {"image": 0, "images": 0}
        ).skip(skip)

        if limit is not None:
            cursor = cursor.limit(limit)

        raw_foods = list(cursor)

    foods = []

    for food in raw_foods:

        food_id = str(food["_id"])

        external = food.pop("external_image", None)
        has_image = food.pop("has_image", True)

        resolved_image = (
            external
            or (
                f"/api/foods/{food_id}/image"
                if has_image
                else ""
            )
        )

        food["image"] = resolved_image
        food["images"] = (
            [resolved_image]
            if resolved_image
            else []
        )

        foods.append(
            _apply_food_defaults(food)
        )

    return {
        "foods": foods,
        "total": total_all,
        "has_more": (skip + len(foods)) < total_all
    }


# ==========================================================
# FETCH FULL FOODS
# ==========================================================

def _fetch_full_foods_sync(
    restaurant_id: str
) -> list[dict]:

    foods = list(
        foods_collection.find(
            {"restaurant_id": restaurant_id}
        )
    )

    return [
        _apply_food_defaults(food)
        for food in foods
    ]


# ==========================================================
# GET ALL FOODS
# ==========================================================

@router.get("/{restaurant_id}/foods")
async def get_foods(
    restaurant_id: str,
    lite: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: Optional[int] = Query(None, ge=1, le=200),
    restaurant: dict = Depends(verify_restaurant_path)
):

    cache_key = (
        restaurant_id,
        skip,
        limit or 0
    )

    if lite:

        cached = _foods_lite_cache.get(cache_key)

        if cached and time.monotonic() < cached[0]:
            return cached[1]

    if lite:

        payload = await _run_in_auth_queue(
            _fetch_lite_foods_sync,
            restaurant_id,
            skip,
            limit
        )

        _foods_lite_cache[cache_key] = (
            time.monotonic() + FOODS_CACHE_TTL_SECONDS,
            payload
        )

        return payload

    return await _run_in_auth_queue(
        _fetch_full_foods_sync,
        restaurant_id
    )


# ==========================================================
# GET SINGLE FOOD
# ==========================================================

@router.get("/foods/{food_id}")
async def get_single_food(
    food_id: str,
    restaurant: dict = Depends(get_approved_restaurant)
):

    if not ObjectId.is_valid(food_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid food ID"
        )

    restaurant_id = str(restaurant["_id"])

    food = await _run_in_auth_queue(
        foods_collection.find_one,
        {
            "_id": ObjectId(food_id),
            "restaurant_id": restaurant_id
        }
    )

    if not food:
        raise HTTPException(
            status_code=404,
            detail="Food not found"
        )

    return _apply_food_defaults(food)


# ==========================================================
# UPDATE FOOD
# ==========================================================

@router.put("/foods/{food_id}")
async def update_food(
    food_id: str,
    data: FoodCreate,
    restaurant: dict = Depends(get_approved_restaurant)
):

    if not ObjectId.is_valid(food_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid food ID"
        )

    restaurant_id = str(restaurant["_id"])

    food_object_id = ObjectId(food_id)

    existing_food = await _run_in_auth_queue(
        foods_collection.find_one,
        {
            "_id": food_object_id,
            "restaurant_id": restaurant_id
        }
    )

    if not existing_food:
        raise HTTPException(
            status_code=404,
            detail="Food not found"
        )

    updated_food = data.dict()

    if len(updated_food.get("images", [])) > 4:
        raise HTTPException(
            status_code=400,
            detail="Maximum 4 images allowed"
        )

    incoming_images = updated_food.get("images") or []

    if any(
        str(img).startswith("/api/foods/")
        for img in incoming_images
    ):

        updated_food["images"] = existing_food.get(
            "images", []
        )

        updated_food["image"] = existing_food.get(
            "image", ""
        )

    elif incoming_images:

        updated_food["image"] = incoming_images[0]

    updated_food["restaurant_id"] = restaurant_id

    await _run_in_auth_queue(
        foods_collection.update_one,
        {
            "_id": food_object_id,
            "restaurant_id": restaurant_id
        },
        {"$set": updated_food}
    )

    invalidate_restaurant_foods_cache(restaurant_id)

    return {
        "message": "Food updated successfully",
        "food_id": food_id
    }


# ==========================================================
# DELETE FOOD
# ==========================================================

@router.delete("/foods/{food_id}")
async def delete_food(
    food_id: str,
    restaurant: dict = Depends(get_approved_restaurant)
):

    if not ObjectId.is_valid(food_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid food ID"
        )

    restaurant_id = str(restaurant["_id"])

    food_object_id = ObjectId(food_id)

    existing_food = await _run_in_auth_queue(
        foods_collection.find_one,
        {
            "_id": food_object_id,
            "restaurant_id": restaurant_id
        },
        {"_id": 1}
    )

    if not existing_food:
        raise HTTPException(
            status_code=404,
            detail="Food not found"
        )

    result = await _run_in_auth_queue(
        foods_collection.delete_one,
        {
            "_id": food_object_id,
            "restaurant_id": restaurant_id
        }
    )

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=500,
            detail="Unable to delete food"
        )

    invalidate_restaurant_foods_cache(restaurant_id)

    return {
        "message": "Food deleted successfully",
        "food_id": food_id
    }