
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from bson import ObjectId

from app.db_config import db
from app.image_utils import get_cached_image_response
from app.security import require_roles

router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"]
)


class RestaurantStatusUpdate(BaseModel):
    status: str


def _resolve_restaurant_image(restaurant: dict, lite: bool) -> Optional[str]:
    if lite:
        external = restaurant.get("external_image")
        if external:
            return external
        if restaurant.get("has_image"):
            return f"/api/restaurants/{restaurant['_id']}/image"
        return None

    return restaurant.get("image") or restaurant.get("logo") or None


# =====================================
# GET ALL RESTAURANTS
# Public API - used by customer module
# =====================================

@router.get("/")
async def get_restaurants(
    skip: int = Query(0, ge=0),
    limit: Optional[int] = Query(None, ge=1, le=100),
    lite: bool = Query(False),
):
    try:
        total_all = db.restaurants.count_documents({})

        if lite:
            pipeline = [
                {
                    "$project": {
                        "name": 1,
                        "restaurantName": 1,
                        "description": 1,
                        "address": 1,
                        "status": 1,
                        "rating": 1,
                        "has_image": {
                            "$or": [
                                {
                                    "$regexMatch": {
                                        "input": {"$ifNull": ["$image", ""]},
                                        "regex": "^data:image/",
                                    }
                                },
                                {
                                    "$regexMatch": {
                                        "input": {"$ifNull": ["$logo", ""]},
                                        "regex": "^data:image/",
                                    }
                                },
                            ]
                        },
                        "external_image": {
                            "$let": {
                                "vars": {
                                    "raw": {
                                        "$cond": [
                                            {
                                                "$gt": [
                                                    {
                                                        "$strLenCP": {
                                                            "$ifNull": ["$image", ""]
                                                        }
                                                    },
                                                    0,
                                                ]
                                            },
                                            "$image",
                                            {"$ifNull": ["$logo", ""]},
                                        ]
                                    }
                                },
                                "in": {
                                    "$cond": [
                                        {
                                            "$regexMatch": {
                                                "input": "$$raw",
                                                "regex": "^(https?://|/static/)",
                                            }
                                        },
                                        "$$raw",
                                        None,
                                    ]
                                },
                            }
                        },
                    }
                },
                {"$skip": skip},
            ]
            if limit is not None:
                pipeline.append({"$limit": limit})
            restaurants = list(db.restaurants.aggregate(pipeline))
        else:
            cursor = db.restaurants.find({}, {"password": 0}).skip(skip)
            if limit is not None:
                cursor = cursor.limit(limit)
            restaurants = list(cursor)

        public_restaurants = []

        for restaurant in restaurants:
            restaurant_id = str(restaurant["_id"])
            public_restaurants.append({
                "_id": restaurant_id,
                "name": restaurant.get("name") or restaurant.get("restaurantName"),
                "description": restaurant.get("description"),
                "address": restaurant.get("address"),
                "image": _resolve_restaurant_image(restaurant, lite),
                "status": restaurant.get("status"),
                "rating": restaurant.get("rating")
            })

        return {
            "message": "Restaurants fetched successfully",
            "total": len(public_restaurants),
            "total_all": total_all,
            "has_more": (skip + len(public_restaurants)) < total_all,
            "restaurants": public_restaurants
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to fetch restaurants"
        )


@router.get("/{restaurant_id}/image")
async def get_restaurant_image(restaurant_id: str):
    if not ObjectId.is_valid(restaurant_id):
        raise HTTPException(status_code=400, detail="Invalid restaurant ID")

    def load_image():
        doc = db.restaurants.find_one(
            {"_id": ObjectId(restaurant_id)},
            {"image": 1, "logo": 1},
        )
        if not doc:
            return None
        return doc.get("image") or doc.get("logo")

    response = get_cached_image_response(f"restaurant:{restaurant_id}", load_image)
    if response is None:
        raise HTTPException(status_code=404, detail="Restaurant image not found")
    return response


# =====================================
# UPDATE RESTAURANT STATUS
# Admin only
# =====================================

@router.patch("/{restaurant_id}/status")
async def update_restaurant_status(
    restaurant_id: str,
    data: RestaurantStatusUpdate,
    admin: dict = Depends(require_roles("admin"))
):
    if not ObjectId.is_valid(restaurant_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid restaurant ID"
        )

    new_status = data.status.strip().capitalize()

    if new_status not in ["Active", "Inactive"]:
        raise HTTPException(
            status_code=400,
            detail="Status must be Active or Inactive"
        )

    try:
        result = db.restaurants.update_one(
            {"_id": ObjectId(restaurant_id)},
            {"$set": {"status": new_status}}
        )

        if result.matched_count == 0:
            raise HTTPException(
                status_code=404,
                detail="Restaurant not found"
            )

        return {
            "success": True,
            "message": "Restaurant status updated successfully",
            "restaurant_id": restaurant_id,
            "status": new_status
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to update restaurant status"
        )
