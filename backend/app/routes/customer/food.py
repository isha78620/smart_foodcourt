
# from typing import Optional

# from bson import ObjectId
# from fastapi import APIRouter, HTTPException, Query

# from app.db_config import db
# from app.image_utils import get_cached_image_response

# router = APIRouter(
#     prefix="/api/foods",
#     tags=["Foods"]
# )


# def _restaurant_match_query(restaurant_id: Optional[str]) -> dict:
#     if not restaurant_id:
#         return {}

#     candidates: list = [restaurant_id]
#     if ObjectId.is_valid(restaurant_id):
#         candidates.append(ObjectId(restaurant_id))

#     return {
#         "$or": [
#             {"restaurant_id": {"$in": candidates}},
#             {"restaurantId": {"$in": candidates}},
#         ]
#     }


# def _resolve_food_image(food: dict, lite: bool) -> Optional[str]:
#     if lite:
#         external = food.get("external_image")
#         if external:
#             return external
#         if food.get("has_image"):
#             return f"/api/foods/{food['_id']}/image"
#         return None

#     return food.get("image")


# @router.get("/")
# async def get_foods(
#     restaurant_id: Optional[str] = Query(None),
#     skip: int = Query(0, ge=0),
#     limit: Optional[int] = Query(None, ge=1, le=200),
#     lite: bool = Query(False),
# ):
#     try:
#         query = _restaurant_match_query(restaurant_id)
#         total_all = db.foods.count_documents(query)

#         if lite:
#             pipeline = []
#             if query:
#                 pipeline.append({"$match": query})
#             pipeline.extend([
#                 {
#                     "$project": {
#                         "name": 1,
#                         "food_name": 1,
#                         "description": 1,
#                         "price": 1,
#                         "category": 1,
#                         "restaurant_id": 1,
#                         "restaurantId": 1,
#                         "availability": 1,
#                         "available": 1,
#                         "has_image": {
#                             "$regexMatch": {
#                                 "input": {"$ifNull": ["$image", ""]},
#                                 "regex": "^data:image/",
#                             }
#                         },
#                         "external_image": {
#                             "$cond": [
#                                 {
#                                     "$regexMatch": {
#                                         "input": {"$ifNull": ["$image", ""]},
#                                         "regex": "^(https?://|/static/)",
#                                     }
#                                 },
#                                 "$image",
#                                 None,
#                             ]
#                         },
#                     }
#                 },
#                 {"$skip": skip},
#             ])
#             if limit is not None:
#                 pipeline.append({"$limit": limit})
#             foods = list(db.foods.aggregate(pipeline))
#         else:
#             cursor = db.foods.find(query).skip(skip)
#             if limit is not None:
#                 cursor = cursor.limit(limit)
#             foods = list(cursor)

#         public_foods = []

#         for food in foods:
#             resolved_restaurant_id = str(
#                 food.get("restaurant_id")
#                 or food.get("restaurantId")
#                 or ""
#             )
#             public_foods.append({
#                 "_id": str(food["_id"]),
#                 "name": food.get("name") or food.get("food_name"),
#                 "description": food.get("description") or "",
#                 "price": food.get("price", 0),
#                 "image": _resolve_food_image(food, lite),
#                 "category": food.get("category") or "",
#                 "restaurant_id": resolved_restaurant_id,
#                 "restaurantId": resolved_restaurant_id,
#                 "available": food.get(
#                     "availability",
#                     food.get("available", True)
#                 )
#             })

#         return {
#             "success": True,
#             "message": "Foods fetched successfully",
#             "total": len(public_foods),
#             "total_all": total_all,
#             "has_more": (skip + len(public_foods)) < total_all,
#             "foods": public_foods
#         }

#     except Exception as e:
#         print("GET FOODS ERROR:", str(e))
#         raise HTTPException(
#             status_code=500,
#             detail="Failed to fetch foods from database"
#         )


# @router.get("/{food_id}/image")
# async def get_food_image(food_id: str):
#     if not ObjectId.is_valid(food_id):
#         raise HTTPException(status_code=400, detail="Invalid food ID")

#     def load_image():
#         doc = db.foods.find_one({"_id": ObjectId(food_id)}, {"image": 1, "images": 1})
#         if not doc:
#             return None
#         return doc.get("image") or (doc.get("images") or [None])[0]

#     response = get_cached_image_response(f"food:{food_id}", load_image)
#     if response is None:
#         raise HTTPException(status_code=404, detail="Food image not found")
#     return response



# from typing import Optional

# from bson import ObjectId
# from fastapi import APIRouter, HTTPException, Query

# from app.database import database
# from app.image_utils import get_cached_image_response

# router = APIRouter(
#     prefix="/api/foods",
#     tags=["Foods"]
# )


# def _restaurant_match_query(restaurant_id: Optional[str]) -> dict:
#     if not restaurant_id:
#         return {}

#     candidates = [restaurant_id]

#     if ObjectId.is_valid(restaurant_id):
#         candidates.append(ObjectId(restaurant_id))

#     return {
#         "$or": [
#             {"restaurant_id": {"$in": candidates}},
#             {"restaurantId": {"$in": candidates}},
#         ]
#     }


# def _resolve_food_image(food: dict, lite: bool) -> Optional[str]:
#     if lite:
#         external = food.get("external_image")

#         if external:
#             return external

#         if food.get("has_image"):
#             return f"/api/foods/{food['_id']}/image"

#         return None

#     return food.get("image")


# @router.get("/")
# async def get_foods(
#     restaurant_id: Optional[str] = Query(None),
#     skip: int = Query(0, ge=0),
#     limit: Optional[int] = Query(None, ge=1, le=200),
#     lite: bool = Query(False),
# ):
#     try:
#         query = _restaurant_match_query(restaurant_id)

#         total_all = await database.foods.count_documents(query)

#         if lite:
#             pipeline = []

#             if query:
#                 pipeline.append({"$match": query})

#             pipeline.extend([
#                 {
#                     "$project": {
#                         "name": 1,
#                         "food_name": 1,
#                         "description": 1,
#                         "price": 1,
#                         "category": 1,
#                         "restaurant_id": 1,
#                         "restaurantId": 1,
#                         "availability": 1,
#                         "available": 1,
#                         "has_image": {
#                             "$regexMatch": {
#                                 "input": {"$ifNull": ["$image", ""]},
#                                 "regex": "^data:image/",
#                             }
#                         },
#                         "external_image": {
#                             "$cond": [
#                                 {
#                                     "$regexMatch": {
#                                         "input": {"$ifNull": ["$image", ""]},
#                                         "regex": "^(https?://|/static/)",
#                                     }
#                                 },
#                                 "$image",
#                                 None,
#                             ]
#                         },
#                     }
#                 },
#                 {"$skip": skip},
#             ])

#             if limit is not None:
#                 pipeline.append({"$limit": limit})

#             cursor = await database.foods.aggregate(pipeline)
#             foods = await cursor.to_list(length=limit)

#         else:
#             cursor = database.foods.find(query).skip(skip)

#             if limit is not None:
#                 cursor = cursor.limit(limit)

#             foods = await cursor.to_list(length=limit)

#         public_foods = []

#         for food in foods:
#             resolved_restaurant_id = str(
#                 food.get("restaurant_id")
#                 or food.get("restaurantId")
#                 or ""
#             )

#             public_foods.append({
#                 "_id": str(food["_id"]),
#                 "name": food.get("name") or food.get("food_name"),
#                 "description": food.get("description") or "",
#                 "price": food.get("price", 0),
#                 "image": _resolve_food_image(food, lite),
#                 "category": food.get("category") or "",
#                 "restaurant_id": resolved_restaurant_id,
#                 "restaurantId": resolved_restaurant_id,
#                 "available": food.get(
#                     "availability",
#                     food.get("available", True)
#                 )
#             })

#         return {
#             "success": True,
#             "message": "Foods fetched successfully",
#             "total": len(public_foods),
#             "total_all": total_all,
#             "has_more": (skip + len(public_foods)) < total_all,
#             "foods": public_foods
#         }

#     except Exception as e:
#         print("GET FOODS ERROR:", str(e))

#         raise HTTPException(
#             status_code=500,
#             detail="Failed to fetch foods from database"
#         )


# @router.get("/{food_id}/image")
# async def get_food_image(food_id: str):
#     if not ObjectId.is_valid(food_id):
#         raise HTTPException(
#             status_code=400,
#             detail="Invalid food ID"
#         )

#     def load_image():
#         doc = database.foods.find_one(
#             {"_id": ObjectId(food_id)},
#             {"image": 1, "images": 1}
#         )

#         # This image utility is synchronous.
#         # Use the synchronous MongoDB client only for this callback.
#         return doc.get("image") or (doc.get("images") or [None])[0] if doc else None

#     response = get_cached_image_response(
#         f"food:{food_id}",
#         load_image
#     )

#     if response is None:
#         raise HTTPException(
#             status_code=404,
#             detail="Food image not found"
#         )

#     return response





# import logging
# from typing import Optional
# import traceback

# from bson import ObjectId
# from fastapi import APIRouter, HTTPException, Query

# from app.database import database
# from app.image_utils import get_cached_image_response


# logger = logging.getLogger(__name__)

# router = APIRouter(
#     prefix="/api/foods",
#     tags=["Foods"]
# )


# def _restaurant_match_query(restaurant_id: Optional[str]) -> dict:
#     if not restaurant_id:
#         return {}

#     candidates = [restaurant_id]

#     if ObjectId.is_valid(restaurant_id):
#         candidates.append(ObjectId(restaurant_id))

#     return {
#         "$or": [
#             {"restaurant_id": {"$in": candidates}},
#             {"restaurantId": {"$in": candidates}},
#         ]
#     }


# def _resolve_food_image(food: dict, lite: bool) -> Optional[str]:
#     if lite:
#         external = food.get("external_image")

#         if external:
#             return external

#         if food.get("has_image"):
#             return f"/api/foods/{food['_id']}/image"

#         return None

#     return food.get("image") or (
#         food.get("images") or [None]
#     )[0]


# # ==========================================================
# # GET ALL FOODS
# # ==========================================================

# @router.get("/")
# async def get_foods(
#     restaurant_id: Optional[str] = Query(None),
#     skip: int = Query(0, ge=0),
#     limit: Optional[int] = Query(None, ge=1, le=200),
#     lite: bool = Query(False),
# ):
#     try:
#         query = _restaurant_match_query(restaurant_id)

#         total_all = await database.foods.count_documents(query)

#         if lite:
#             pipeline = []

#             if query:
#                 pipeline.append({"$match": query})

#             pipeline.extend([
#                 {
#                     "$project": {
#                         "name": 1,
#                         "food_name": 1,
#                         "description": 1,
#                         "price": 1,
#                         "category": 1,
#                         "restaurant_id": 1,
#                         "restaurantId": 1,
#                         "availability": 1,
#                         "available": 1,

#                         "has_image": {
#                             "$or": [
#                                 {
#                                     "$gt": [
#                                         {
#                                             "$strLenCP": {
#                                                 "$convert": {
#                                                     "input": {
#                                                         "$ifNull": [
#                                                             "$image",
#                                                             ""
#                                                         ]
#                                                     },
#                                                     "to": "string",
#                                                     "onError": "",
#                                                     "onNull": ""
#                                                 }
#                                             }
#                                         },
#                                         0
#                                     ]
#                                 },
#                                 {
#                                     "$gt": [
#                                         {
#                                             "$size": {
#                                                 "$ifNull": [
#                                                     "$images",
#                                                     []
#                                                 ]
#                                             }
#                                         },
#                                         0
#                                     ]
#                                 }
#                             ]
#                         },

#                         "external_image": {
#                             "$let": {
#                                 "vars": {
#                                     "raw": {
#                                         "$convert": {
#                                             "input": {
#                                                 "$ifNull": [
#                                                     "$image",
#                                                     ""
#                                                 ]
#                                             },
#                                             "to": "string",
#                                             "onError": "",
#                                             "onNull": ""
#                                         }
#                                     }
#                                 },
#                                 "in": {
#                                     "$cond": [
#                                         {
#                                             "$regexMatch": {
#                                                 "input": "$$raw",
#                                                 "regex": "^(https?://|/static/)"
#                                             }
#                                         },
#                                         "$$raw",
#                                         None
#                                     ]
#                                 }
#                             }
#                         }
#                     }
#                 },
#                 {"$skip": skip}
#             ])

#             if limit is not None:
#                 pipeline.append({"$limit": limit})

#             # Motor aggregate() returns an async cursor.
#             # Do not use await before aggregate().
#             cursor = database.foods.aggregate(pipeline)

#             foods = await cursor.to_list(length=limit)

#         else:
#             cursor = database.foods.find(query).skip(skip)

#             if limit is not None:
#                 cursor = cursor.limit(limit)

#             foods = await cursor.to_list(length=limit)

#         public_foods = []

#         for food in foods:
#             resolved_restaurant_id = str(
#                 food.get("restaurant_id")
#                 or food.get("restaurantId")
#                 or ""
#             )

#             public_foods.append({
#                 "_id": str(food["_id"]),
#                 "name": food.get("name") or food.get("food_name"),
#                 "description": food.get("description") or "",
#                 "price": food.get("price", 0),
#                 "image": _resolve_food_image(food, lite),
#                 "category": food.get("category") or "",
#                 "restaurant_id": resolved_restaurant_id,
#                 "restaurantId": resolved_restaurant_id,

#                 "available": food.get(
#                     "availability",
#                     food.get("available", True)
#                 ),

#                 "availability": food.get(
#                     "availability",
#                     food.get("available", True)
#                 )
#             })

#         return {
#             "success": True,
#             "message": "Foods fetched successfully",
#             "total": len(public_foods),
#             "total_all": total_all,
#             "has_more": (skip + len(public_foods)) < total_all,
#             "foods": public_foods
#         }

#     # except Exception:
#     #     logger.exception("GET FOODS ERROR")

#     #     raise HTTPException(
#     #         status_code=500,
#     #         detail="Failed to fetch foods from database"
#     #     )

#     except Exception as e:
#     print("\n========== FOOD API ERROR ==========", flush=True)
#     traceback.print_exc()
#     print("ERROR MESSAGE:", repr(e), flush=True)
#     print("====================================\n", flush=True)

#     raise HTTPException(
#         status_code=500,
#         detail=str(e)
#     )


# # ==========================================================
# # GET FOOD IMAGE
# # ==========================================================

# @router.get("/{food_id}/image")
# async def get_food_image(food_id: str):

#     if not ObjectId.is_valid(food_id):
#         raise HTTPException(
#             status_code=400,
#             detail="Invalid food ID"
#         )

#     try:
#         # Motor find_one() is asynchronous, so await it.
#         doc = await database.foods.find_one(
#             {"_id": ObjectId(food_id)},
#             {
#                 "image": 1,
#                 "images": 1
#             }
#         )

#         if not doc:
#             raise HTTPException(
#                 status_code=404,
#                 detail="Food not found"
#             )

#         image_source = doc.get("image") or (
#             doc.get("images") or [None]
#         )[0]

#         # The image utility expects a synchronous callback.
#         # The database query has already completed asynchronously.
#         response = get_cached_image_response(
#             f"food:{food_id}",
#             lambda: image_source
#         )

#         if response is None:
#             raise HTTPException(
#                 status_code=404,
#                 detail="Food image not found"
#             )

#         return response

#     except HTTPException:
#         raise

#     except Exception:
#         logger.exception("GET FOOD IMAGE ERROR")

#         raise HTTPException(
#             status_code=500,
#             detail="Failed to fetch food image"
#         )



# import logging
# from typing import Optional

# from bson import ObjectId
# from fastapi import APIRouter, HTTPException, Query

# from app.database import database
# from app.image_utils import get_cached_image_response


# logger = logging.getLogger(__name__)

# router = APIRouter(
#     prefix="/api/foods",
#     tags=["Foods"]
# )


# def _restaurant_match_query(restaurant_id: Optional[str]) -> dict:
#     if not restaurant_id:
#         return {}

#     candidates = [restaurant_id]

#     if ObjectId.is_valid(restaurant_id):
#         candidates.append(ObjectId(restaurant_id))

#     return {
#         "$or": [
#             {"restaurant_id": {"$in": candidates}},
#             {"restaurantId": {"$in": candidates}},
#         ]
#     }


# def _resolve_food_image(food: dict, lite: bool) -> Optional[str]:
#     if lite:
#         external = food.get("external_image")

#         if external:
#             return external

#         if food.get("has_image"):
#             return f"/api/foods/{food['_id']}/image"

#         return None

#     return food.get("image") or (
#         food.get("images") or [None]
#     )[0]


# # ==========================================================
# # GET ALL FOODS
# # ==========================================================

# @router.get("/")
# async def get_foods(
#     restaurant_id: Optional[str] = Query(None),
#     skip: int = Query(0, ge=0),
#     limit: Optional[int] = Query(None, ge=1, le=200),
#     lite: bool = Query(False),
# ):
#     try:
#         query = _restaurant_match_query(restaurant_id)

#         total_all = await database.foods.count_documents(query)

#         if lite:
#             pipeline = []

#             if query:
#                 pipeline.append({"$match": query})

#             pipeline.extend([
#                 {
#                     "$project": {
#                         "name": 1,
#                         "food_name": 1,
#                         "description": 1,
#                         "price": 1,
#                         "category": 1,
#                         "restaurant_id": 1,
#                         "restaurantId": 1,
#                         "availability": 1,
#                         "available": 1,

#                         "has_image": {
#                             "$or": [
#                                 {
#                                     "$gt": [
#                                         {
#                                             "$strLenCP": {
#                                                 "$convert": {
#                                                     "input": {
#                                                         "$ifNull": [
#                                                             "$image",
#                                                             ""
#                                                         ]
#                                                     },
#                                                     "to": "string",
#                                                     "onError": "",
#                                                     "onNull": ""
#                                                 }
#                                             }
#                                         },
#                                         0
#                                     ]
#                                 },
#                                 {
#                                     "$cond": [
#                                         {"$isArray": "$images"},
#                                         {
#                                             "$gt": [
#                                                 {"$size": "$images"},
#                                                 0
#                                             ]
#                                         },
#                                         False
#                                     ]
#                                 }
#                             ]
#                         },

#                         "external_image": {
#                             "$let": {
#                                 "vars": {
#                                     "raw": {
#                                         "$convert": {
#                                             "input": {
#                                                 "$ifNull": [
#                                                     "$image",
#                                                     ""
#                                                 ]
#                                             },
#                                             "to": "string",
#                                             "onError": "",
#                                             "onNull": ""
#                                         }
#                                     }
#                                 },
#                                 "in": {
#                                     "$cond": [
#                                         {
#                                             "$regexMatch": {
#                                                 "input": "$$raw",
#                                                 "regex": "^(https?://|/static/)"
#                                             }
#                                         },
#                                         "$$raw",
#                                         None
#                                     ]
#                                 }
#                             }
#                         }
#                     }
#                 },
#                 {"$skip": skip}
#             ])

#             if limit is not None:
#                 pipeline.append({"$limit": limit})

#             # # Motor aggregate() returns an async cursor.
#             # cursor = database.foods.aggregate(pipeline)

#             # foods = await cursor.to_list(length=limit)

    
#         else:
#             cursor = database.foods.find(query).skip(skip)

#             if limit is not None:
#                 cursor = cursor.limit(limit)

#             foods = await cursor.to_list(length=limit)

#         public_foods = []

#         for food in foods:
#             resolved_restaurant_id = str(
#                 food.get("restaurant_id")
#                 or food.get("restaurantId")
#                 or ""
#             )

#             public_foods.append({
#                 "_id": str(food["_id"]),
#                 "name": food.get("name") or food.get("food_name"),
#                 "description": food.get("description") or "",
#                 "price": food.get("price", 0),
#                 "image": _resolve_food_image(food, lite),
#                 "category": food.get("category") or "",
#                 "restaurant_id": resolved_restaurant_id,
#                 "restaurantId": resolved_restaurant_id,

#                 "available": food.get(
#                     "availability",
#                     food.get("available", True)
#                 ),

#                 "availability": food.get(
#                     "availability",
#                     food.get("available", True)
#                 )
#             })

#         return {
#             "success": True,
#             "message": "Foods fetched successfully",
#             "total": len(public_foods),
#             "total_all": total_all,
#             "has_more": (skip + len(public_foods)) < total_all,
#             "foods": public_foods
#         }

#     except Exception:
#         logger.exception("GET FOODS ERROR")

#         raise HTTPException(
#             status_code=500,
#             detail="Failed to fetch foods from database"
#         )


# # ==========================================================
# # GET FOOD IMAGE
# # ==========================================================

# @router.get("/{food_id}/image")
# async def get_food_image(food_id: str):

#     if not ObjectId.is_valid(food_id):
#         raise HTTPException(
#             status_code=400,
#             detail="Invalid food ID"
#         )

#     try:
#         # Fetch the image asynchronously from MongoDB.
#         doc = await database.foods.find_one(
#             {"_id": ObjectId(food_id)},
#             {
#                 "image": 1,
#                 "images": 1
#             }
#         )

#         if not doc:
#             raise HTTPException(
#                 status_code=404,
#                 detail="Food not found"
#             )

#         image_source = doc.get("image") or (
#             doc.get("images") or [None]
#         )[0]

#         # Image utility accepts a synchronous callback.
#         response = get_cached_image_response(
#             f"food:{food_id}",
#             lambda: image_source
#         )

#         if response is None:
#             raise HTTPException(
#                 status_code=404,
#                 detail="Food image not found"
#             )

#         return response

#     except HTTPException:
#         raise

#     except Exception:
#         logger.exception("GET FOOD IMAGE ERROR")

#         raise HTTPException(
#             status_code=500,
#             detail="Failed to fetch food image"
#         )





import inspect
import logging
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query

from app.database import database
from app.image_utils import get_cached_image_response


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/foods",
    tags=["Foods"]
)


def _restaurant_match_query(restaurant_id: Optional[str]) -> dict:
    if not restaurant_id:
        return {}

    candidates = [restaurant_id]

    if ObjectId.is_valid(restaurant_id):
        candidates.append(ObjectId(restaurant_id))

    return {
        "$or": [
            {"restaurant_id": {"$in": candidates}},
            {"restaurantId": {"$in": candidates}},
        ]
    }


def _resolve_food_image(food: dict, lite: bool) -> Optional[str]:
    if lite:
        external = food.get("external_image")

        if external:
            return external

        if food.get("has_image"):
            return f"/api/foods/{food['_id']}/image"

        return None

    return food.get("image") or (
        food.get("images") or [None]
    )[0]


# ==========================================================
# GET ALL FOODS
# ==========================================================

@router.get("/")
async def get_foods(
    restaurant_id: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: Optional[int] = Query(None, ge=1, le=200),
    lite: bool = Query(False),
):
    try:
        query = _restaurant_match_query(restaurant_id)

        total_all = await database.foods.count_documents(query)

        if lite:
            pipeline = []

            if query:
                pipeline.append({"$match": query})

            pipeline.extend([
                {
                    "$project": {
                        "name": 1,
                        "food_name": 1,
                        "description": 1,
                        "price": 1,
                        "category": 1,
                        "restaurant_id": 1,
                        "restaurantId": 1,
                        "availability": 1,
                        "available": 1,

                        "has_image": {
                            "$or": [
                                {
                                    "$gt": [
                                        {
                                            "$strLenCP": {
                                                "$convert": {
                                                    "input": {
                                                        "$ifNull": [
                                                            "$image",
                                                            ""
                                                        ]
                                                    },
                                                    "to": "string",
                                                    "onError": "",
                                                    "onNull": ""
                                                }
                                            }
                                        },
                                        0
                                    ]
                                },
                                {
                                    "$cond": [
                                        {"$isArray": "$images"},
                                        {
                                            "$gt": [
                                                {"$size": "$images"},
                                                0
                                            ]
                                        },
                                        False
                                    ]
                                }
                            ]
                        },

                        "external_image": {
                            "$let": {
                                "vars": {
                                    "raw": {
                                        "$convert": {
                                            "input": {
                                                "$ifNull": [
                                                    "$image",
                                                    ""
                                                ]
                                            },
                                            "to": "string",
                                            "onError": "",
                                            "onNull": ""
                                        }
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
            ])

            if limit is not None:
                pipeline.append({"$limit": limit})

            # Supports both Motor and PyMongo Async.
            aggregate_result = database.foods.aggregate(pipeline)

            if inspect.isawaitable(aggregate_result):
                cursor = await aggregate_result
            else:
                cursor = aggregate_result

            foods = await cursor.to_list(length=limit)

        else:
            cursor = database.foods.find(query).skip(skip)

            if limit is not None:
                cursor = cursor.limit(limit)

            foods = await cursor.to_list(length=limit)

        public_foods = []

        for food in foods:
            resolved_restaurant_id = str(
                food.get("restaurant_id")
                or food.get("restaurantId")
                or ""
            )

            public_foods.append({
                "_id": str(food["_id"]),
                "name": food.get("name") or food.get("food_name"),
                "description": food.get("description") or "",
                "price": food.get("price", 0),
                "image": _resolve_food_image(food, lite),
                "category": food.get("category") or "",
                "restaurant_id": resolved_restaurant_id,
                "restaurantId": resolved_restaurant_id,

                "available": food.get(
                    "availability",
                    food.get("available", True)
                ),

                "availability": food.get(
                    "availability",
                    food.get("available", True)
                )
            })

        return {
            "success": True,
            "message": "Foods fetched successfully",
            "total": len(public_foods),
            "total_all": total_all,
            "has_more": (skip + len(public_foods)) < total_all,
            "foods": public_foods
        }

    except Exception:
        logger.exception("GET FOODS ERROR")

        raise HTTPException(
            status_code=500,
            detail="Failed to fetch foods from database"
        )


# ==========================================================
# GET FOOD IMAGE
# ==========================================================

@router.get("/{food_id}/image")
async def get_food_image(food_id: str):

    if not ObjectId.is_valid(food_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid food ID"
        )

    try:
        doc = await database.foods.find_one(
            {"_id": ObjectId(food_id)},
            {
                "image": 1,
                "images": 1
            }
        )

        if not doc:
            raise HTTPException(
                status_code=404,
                detail="Food not found"
            )

        image_source = doc.get("image") or (
            doc.get("images") or [None]
        )[0]

        response = get_cached_image_response(
            f"food:{food_id}",
            lambda: image_source
        )

        if response is None:
            raise HTTPException(
                status_code=404,
                detail="Food image not found"
            )

        return response

    except HTTPException:
        raise

    except Exception:
        logger.exception("GET FOOD IMAGE ERROR")

        raise HTTPException(
            status_code=500,
            detail="Failed to fetch food image"
        )
