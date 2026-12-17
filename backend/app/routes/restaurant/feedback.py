
# from fastapi import APIRouter, Depends, HTTPException
# from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
# from jose import jwt, JWTError
# from bson import ObjectId

# from app.database import database
# from app.routes.restaurant.restaurant import SECRET_KEY, ALGORITHM


# router = APIRouter(
#     prefix="/api/restaurant-feedback",
#     tags=["Restaurant Feedback"]
# )

# security = HTTPBearer(auto_error=False)


# # ==========================================================
# # VERIFY RESTAURANT LOGIN TOKEN
# # ==========================================================

# async def get_current_restaurant(
#     credentials: HTTPAuthorizationCredentials = Depends(security)
# ):
#     if not credentials:
#         raise HTTPException(
#             status_code=401,
#             detail="Restaurant login required"
#         )

#     token = credentials.credentials

#     try:
#         payload = jwt.decode(
#             token,
#             SECRET_KEY,
#             algorithms=[ALGORITHM]
#         )

#         restaurant_id = payload.get("restaurant_id")

#         if not restaurant_id or not ObjectId.is_valid(restaurant_id):
#             raise HTTPException(
#                 status_code=401,
#                 detail="Invalid restaurant token"
#             )

#     except JWTError:
#         raise HTTPException(
#             status_code=401,
#             detail="Invalid or expired restaurant token"
#         )

#     restaurant = await database.restaurants.find_one(
#         {"_id": ObjectId(restaurant_id)},
#         {"_id": 1, "restaurantName": 1, "name": 1},
#     )

#     if not restaurant:
#         raise HTTPException(
#             status_code=401,
#             detail="Restaurant account not found"
#         )

#     return restaurant


# # ==========================================================
# # GET FEEDBACK FOR LOGGED-IN RESTAURANT
# # ==========================================================


# @router.get("/my-feedback")
# async def get_my_restaurant_feedback(
#     restaurant=Depends(get_current_restaurant)
# ):
#     restaurant_id = str(restaurant["_id"])

#     feedback_cursor = database.feedback.find({
#         "restaurant_id": {
#             "$in": [restaurant_id, ObjectId(restaurant_id)]
#         }
#     }).sort("created_at", -1)

#     feedback_records = await feedback_cursor.to_list(length=500)

#     # Batch-fetch referenced orders in 1 projected query instead of N+1 round-trips.
#     raw_order_ids = []
#     for item in feedback_records:
#         oid = str(item.get("order_id", ""))
#         if oid:
#             raw_order_ids.append(ObjectId(oid) if ObjectId.is_valid(oid) else oid)

#     orders_by_id: dict[str, dict] = {}
#     if raw_order_ids:
#         order_docs = await database.orders.find(
#             {"_id": {"$in": raw_order_ids}},
#             {"_id": 1, "items": 1, "created_at": 1},
#         ).to_list(length=len(raw_order_ids))
#         for doc in order_docs:
#             orders_by_id[str(doc["_id"])] = doc

#     # Batch-fetch any missing food names in 1 projected query (without base64 images).
#     needed_food_ids = []
#     for doc in orders_by_id.values():
#         for food in doc.get("items", []):
#             food_name = food.get("name") or food.get("food_name", "")
#             food_id = food.get("food_id")
#             if food_id and (
#                 not food_name
#                 or food_name.strip().lower()
#                 == food.get("restaurant_name", "").strip().lower()
#             ):
#                 needed_food_ids.append(
#                     ObjectId(str(food_id)) if ObjectId.is_valid(str(food_id)) else str(food_id)
#                 )

#     foods_by_id: dict[str, dict] = {}
#     if needed_food_ids:
#         food_docs = await database.foods.find(
#             {"_id": {"$in": needed_food_ids}},
#             {"_id": 1, "name": 1, "food_name": 1},
#         ).to_list(length=len(needed_food_ids))
#         for fdoc in food_docs:
#             foods_by_id[str(fdoc["_id"])] = fdoc

#     feedbacks = []
#     for item in feedback_records:
#         order_id = str(item.get("order_id", ""))
#         order = orders_by_id.get(order_id)
#         food_names = []

#         if order:
#             for food in order.get("items", []):
#                 food_name = food.get("name") or food.get("food_name", "")
#                 food_id = food.get("food_id")

#                 if food_id and (
#                     not food_name
#                     or food_name.strip().lower()
#                     == food.get("restaurant_name", "").strip().lower()
#                 ):
#                     food_doc = foods_by_id.get(str(food_id))
#                     if food_doc:
#                         food_name = (
#                             food_doc.get("name")
#                             or food_doc.get("food_name")
#                             or food_name
#                         )

#                 if food_name and food_name not in food_names:
#                     food_names.append(food_name)

#         food_name = ", ".join(food_names) if food_names else "Food item"
#         order_date = order.get("created_at") if order else None

#         feedbacks.append({
#             "_id": str(item["_id"]),
#             "order_id": order_id,
#             "order_number": item.get("order_number", ""),
#             "food_name": food_name,
#             "food_item_name": food_name,
#             "order_date": order_date,
#             "order_created_at": order_date,
#             "customer_name": item.get("customer_name", "Customer"),
#             "customer_email": item.get("customer_email", ""),
#             "rating": int(item.get("rating", 0)),
#             "comment": item.get("comment", ""),
#             "created_at": item.get("created_at"),
#             "restaurant_name": item.get(
#                 "restaurant_name",
#                 restaurant.get("restaurantName", "")
#             )
#         })

#     total_reviews = len(feedbacks)

#     average_rating = (
#         round(sum(f["rating"] for f in feedbacks) / total_reviews, 1)
#         if total_reviews else 0
#     )

#     positive_reviews = sum(1 for f in feedbacks if f["rating"] >= 4)
#     five_star_reviews = sum(1 for f in feedbacks if f["rating"] == 5)

#     return {
#         "success": True,
#         "restaurant_id": restaurant_id,
#         "restaurant_name": restaurant.get("restaurantName", ""),
#         "total_reviews": total_reviews,
#         "average_rating": average_rating,
#         "positive_reviews": positive_reviews,
#         "five_star_reviews": five_star_reviews,
#         "feedbacks": feedbacks
#     }


from fastapi import APIRouter, Depends
from bson import ObjectId

from app.database import database
from app.restaurant_security import get_approved_restaurant


router = APIRouter(
    prefix="/api/restaurant-feedback",
    tags=["Restaurant Feedback"]
)


# ==========================================================
# GET FEEDBACK FOR LOGGED-IN, APPROVED RESTAURANT
# ==========================================================

@router.get("/my-feedback")
async def get_my_restaurant_feedback(
    restaurant: dict = Depends(get_approved_restaurant)
):
    restaurant_id = str(restaurant["_id"])

    # Get feedback belonging only to the logged-in restaurant.
    feedback_cursor = database.feedback.find({
        "restaurant_id": {
            "$in": [restaurant_id, ObjectId(restaurant_id)]
        }
    }).sort("created_at", -1)

    feedback_records = await feedback_cursor.to_list(length=500)

    # ======================================================
    # FETCH RELATED ORDERS IN ONE QUERY
    # ======================================================

    raw_order_ids = []

    for item in feedback_records:
        order_id = str(item.get("order_id", ""))

        if order_id:
            raw_order_ids.append(
                ObjectId(order_id)
                if ObjectId.is_valid(order_id)
                else order_id
            )

    orders_by_id: dict[str, dict] = {}

    if raw_order_ids:
        order_docs = await database.orders.find(
            {"_id": {"$in": raw_order_ids}},
            {
                "_id": 1,
                "items": 1,
                "created_at": 1
            }
        ).to_list(length=len(raw_order_ids))

        for doc in order_docs:
            orders_by_id[str(doc["_id"])] = doc

    # ======================================================
    # FETCH MISSING FOOD NAMES IN ONE QUERY
    # ======================================================

    needed_food_ids = []

    for doc in orders_by_id.values():
        for food in doc.get("items", []):
            food_name = food.get("name") or food.get("food_name", "")
            food_id = food.get("food_id")

            if food_id and (
                not food_name
                or food_name.strip().lower()
                == food.get("restaurant_name", "").strip().lower()
            ):
                food_id = str(food_id)

                needed_food_ids.append(
                    ObjectId(food_id)
                    if ObjectId.is_valid(food_id)
                    else food_id
                )

    foods_by_id: dict[str, dict] = {}

    if needed_food_ids:
        food_docs = await database.foods.find(
            {"_id": {"$in": needed_food_ids}},
            {
                "_id": 1,
                "name": 1,
                "food_name": 1
            }
        ).to_list(length=len(needed_food_ids))

        for food_doc in food_docs:
            foods_by_id[str(food_doc["_id"])] = food_doc

    # ======================================================
    # FORMAT FEEDBACK RESPONSE
    # ======================================================

    feedbacks = []

    for item in feedback_records:
        order_id = str(item.get("order_id", ""))
        order = orders_by_id.get(order_id)

        food_names = []

        if order:
            for food in order.get("items", []):
                food_name = food.get("name") or food.get("food_name", "")
                food_id = food.get("food_id")

                if food_id and (
                    not food_name
                    or food_name.strip().lower()
                    == food.get("restaurant_name", "").strip().lower()
                ):
                    food_doc = foods_by_id.get(str(food_id))

                    if food_doc:
                        food_name = (
                            food_doc.get("name")
                            or food_doc.get("food_name")
                            or food_name
                        )

                if food_name and food_name not in food_names:
                    food_names.append(food_name)

        food_name = (
            ", ".join(food_names)
            if food_names
            else "Food item"
        )

        order_date = order.get("created_at") if order else None

        feedbacks.append({
            "_id": str(item["_id"]),
            "order_id": order_id,
            "order_number": item.get("order_number", ""),
            "food_name": food_name,
            "food_item_name": food_name,
            "order_date": order_date,
            "order_created_at": order_date,
            "customer_name": item.get("customer_name", "Customer"),
            "customer_email": item.get("customer_email", ""),
            "rating": int(item.get("rating", 0)),
            "comment": item.get("comment", ""),
            "created_at": item.get("created_at"),
            "restaurant_name": item.get(
                "restaurant_name",
                restaurant.get("restaurantName", "")
            )
        })

    # ======================================================
    # FEEDBACK STATISTICS
    # ======================================================

    total_reviews = len(feedbacks)

    average_rating = (
        round(
            sum(feedback["rating"] for feedback in feedbacks)
            / total_reviews,
            1
        )
        if total_reviews
        else 0
    )

    positive_reviews = sum(
        1 for feedback in feedbacks
        if feedback["rating"] >= 4
    )

    five_star_reviews = sum(
        1 for feedback in feedbacks
        if feedback["rating"] == 5
    )

    # ======================================================
    # FINAL RESPONSE
    # ======================================================

    return {
        "success": True,
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant.get("restaurantName", ""),
        "total_reviews": total_reviews,
        "average_rating": average_rating,
        "positive_reviews": positive_reviews,
        "five_star_reviews": five_star_reviews,
        "feedbacks": feedbacks
    }