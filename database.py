from typing import List, Dict, Any, Optional
from pymongo import MongoClient, ASCENDING, DESCENDING

class Database:
    def __init__(self, mongo_uri: str = "mongodb://localhost:27017", db_name: str = "autoparts"):
        self.mongo_uri = mongo_uri
        self.db_name = db_name
        self.client = MongoClient(mongo_uri)
        self.db = self.client[db_name]

    def get_connection(self):
        """Получить объект базы данных (для совместимости)"""
        return self.db

    def check_database_health(self) -> Dict[str, Any]:
        """Проверить здоровье базы данных"""
        try:
            self.client.admin.command("ping")
            collections = self.db.list_collection_names()
            return {
                "status": "healthy",
                "collections": collections,
                "collection_count": len(collections),
                "database": self.db_name,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "database": self.db_name,
            }


    def get_parts_by_car_model(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить все запчасти для указанной модели автомобиля"""
        car_model_normalized = car_model.strip().lower()
        find_car_pipeline = [
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand_name": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$match": {
                    "$or": [
                        {
                            "$expr": {
                                "$eq": [
                                    {"$toLower": {"$trim": {"input": "$name"}}},
                                    car_model_normalized,
                                ]
                            }
                        },
                        {"name": {"$regex": car_model_normalized, "$options": "i"}},
                    ]
                }
            },
            {"$limit": 1},
        ]
        car_result = list(self.db.car_models.aggregate(find_car_pipeline))
        if not car_result:
            return []
        car_doc = car_result[0]
        car_id = car_doc["id"]
        car_brand = car_doc.get("brand_name") or "Неизвестно"
        car_name = car_doc.get("name", "")
        car_years = car_doc.get("production_years", "")

        pipeline = [
            {"$match": {"car_model_id": car_id}},
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": "part_categories",
                    "localField": "part_info.category_id",
                    "foreignField": "id",
                    "as": "category_info",
                }
            },
            {
                "$addFields": {
                    "category_name": {"$arrayElemAt": ["$category_info.category_name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "part_manufacturers",
                    "localField": "part_info.manufacturer_id",
                    "foreignField": "id",
                    "as": "manufacturer_info",
                }
            },
            {
                "$addFields": {
                    "manufacturer_name": {"$arrayElemAt": ["$manufacturer_info.name", 0]},
                }
            },
            {
                "$addFields": {
                    "part_id_field": "$part_info.id",
                    "part_number": "$part_info.part_number",
                    "part_name": "$part_info.name",
                    "description": "$part_info.description",
                    "price": "$part_info.price",
                    "quantity_in_stock": "$part_info.quantity_in_stock",
                    "compatibility_notes": {
                        "$ifNull": ["$compatibility_notes", "Нет информации"]
                    },
                    "installation_complexity": {
                        "$ifNull": ["$installation_complexity", 2]
                    },
                    "category": {"$ifNull": ["$category_name", "Неизвестно"]},
                    "manufacturer": {"$ifNull": ["$manufacturer_name", "Неизвестно"]},
                    "car_brand": car_brand,
                    "car_model": car_name,
                    "production_years": car_years,
                    "stock_status": {
                        "$switch": {
                            "branches": [
                                {
                                    "case": {"$gt": ["$part_info.quantity_in_stock", 10]},
                                    "then": "В наличии",
                                },
                                {
                                    "case": {"$gt": ["$part_info.quantity_in_stock", 0]},
                                    "then": "Мало",
                                },
                            ],
                            "default": "Нет в наличии",
                        }
                    },
                    "price_category": {
                        "$switch": {
                            "branches": [
                                {"case": {"$lt": ["$part_info.price", 2000]}, "then": "Бюджет"},
                                {"case": {"$lt": ["$part_info.price", 5000]}, "then": "Средняя"},
                                {"case": {"$lt": ["$part_info.price", 10000]}, "then": "Выше средней"},
                            ],
                            "default": "Премиум",
                        }
                    },
                }
            },
            {
                "$addFields": {
                    "category_sort_order": {
                        "$switch": {
                            "branches": [
                                {"case": {"$eq": ["$category", "Моторные масла"]}, "then": 1},
                                {"case": {"$eq": ["$category", "Фильтры"]}, "then": 2},
                                {"case": {"$eq": ["$category", "Свечи зажигания"]}, "then": 3},
                                {"case": {"$eq": ["$category", "Тормозная система"]}, "then": 4},
                                {"case": {"$eq": ["$category", "Подвеска"]}, "then": 5},
                                {"case": {"$eq": ["$category", "Электрика"]}, "then": 6},
                                {"case": {"$eq": ["$category", "Кузовные детали"]}, "then": 7},
                            ],
                            "default": 8,
                        }
                    }
                }
            },
            {"$sort": {"category_sort_order": ASCENDING, "price": ASCENDING}},
            {
                "$project": {
                    "_id": 0,
                    "id": "$part_id_field",
                    "part_number": 1,
                    "part_name": 1,
                    "description": 1,
                    "category": 1,
                    "manufacturer": 1,
                    "price": 1,
                    "quantity_in_stock": 1,
                    "car_brand": 1,
                    "car_model": 1,
                    "production_years": 1,
                    "compatibility_notes": 1,
                    "installation_complexity": 1,
                    "stock_status": 1,
                    "price_category": 1,
                }
            },
        ]
        try:
            results = list(self.db.part_compatibility.aggregate(pipeline))
            print(f"DEBUG: Найдено записей: {len(results)}")
            return results
        except Exception as e:
            print(f"Database error in get_parts_by_car_model: {e}")
            raise


    def get_available_car_models(self) -> List[Dict[str, Any]]:
        """Получить список всех доступных моделей автомобилей с количеством запчастей"""
        pipeline = [
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand_name": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "part_compatibility",
                    "localField": "id",
                    "foreignField": "car_model_id",
                    "as": "compatibility",
                }
            },
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "compatibility.part_id",
                    "foreignField": "id",
                    "as": "parts",
                }
            },
            {
                "$addFields": {
                    "available_parts_count": {"$size": {"$ifNull": ["$parts", []]}},
                    "prices": {
                        "$map": {
                            "input": {"$ifNull": ["$parts", []]},
                            "as": "p",
                            "in": "$$p.price",
                        }
                    },
                }
            },
            {"$match": {"available_parts_count": {"$gt": 0}}},
            {
                "$addFields": {
                    "avg_part_price": {
                        "$avg": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                    "min_part_price": {
                        "$min": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                    "max_part_price": {
                        "$max": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                }
            },
            {"$sort": {"brand_name": ASCENDING, "name": ASCENDING}},
            {
                "$project": {
                    "_id": 0,
                    "brand": "$brand_name",
                    "model": "$name",
                    "production_years": 1,
                    "available_parts_count": 1,
                    "avg_part_price": 1,
                    "min_part_price": 1,
                    "max_part_price": 1,
                }
            },
        ]
        try:
            results = list(self.db.car_models.aggregate(pipeline))
            return results
        except Exception as e:
            print(f"Database error in get_available_car_models: {e}")
            raise


    def search_parts(self, car_model: str, search_term: str) -> List[Dict[str, Any]]:
        """Поиск запчастей по названию или описанию"""
        car_model_normalized = car_model.strip().lower()
        search_pattern = f".*{search_term}.*"
        find_car_pipeline = [
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand_name": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$match": {
                    "$or": [
                        {
                            "$expr": {
                                "$eq": [
                                    {"$toLower": {"$trim": {"input": "$name"}}},
                                    car_model_normalized,
                                ]
                            }
                        },
                        {"name": {"$regex": car_model_normalized, "$options": "i"}},
                    ]
                }
            },
            {"$limit": 1},
        ]
        car_result = list(self.db.car_models.aggregate(find_car_pipeline))
        if not car_result:
            return []
        car_doc = car_result[0]
        car_id = car_doc["id"]
        pipeline = [
            {"$match": {"car_model_id": car_id}},
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$match": {
                    "$or": [
                        {"part_info.name": {"$regex": search_pattern, "$options": "i"}},
                        {"part_info.description": {"$regex": search_pattern, "$options": "i"}},
                        {"part_info.part_number": {"$regex": search_pattern, "$options": "i"}},
                    ]
                }
            },
            {
                "$lookup": {
                    "from": "part_categories",
                    "localField": "part_info.category_id",
                    "foreignField": "id",
                    "as": "category_info",
                }
            },
            {
                "$addFields": {
                    "category_name": {"$arrayElemAt": ["$category_info.category_name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "part_manufacturers",
                    "localField": "part_info.manufacturer_id",
                    "foreignField": "id",
                    "as": "manufacturer_info",
                }
            },
            {
                "$addFields": {
                    "manufacturer_name": {"$arrayElemAt": ["$manufacturer_info.name", 0]},
                }
            },
            {
                "$addFields": {
                    "part_number": "$part_info.part_number",
                    "part_name": "$part_info.name",
                    "description": "$part_info.description",
                    "category": {"$ifNull": ["$category_name", "Неизвестно"]},
                    "manufacturer": {"$ifNull": ["$manufacturer_name", "Неизвестно"]},
                    "price": "$part_info.price",
                    "quantity_in_stock": "$part_info.quantity_in_stock",
                    "compatibility_notes": {
                        "$ifNull": ["$compatibility_notes", "Нет информации"]
                    },
                    "availability": {
                        "$switch": {
                            "branches": [
                                {
                                    "case": {"$gt": ["$part_info.quantity_in_stock", 0]},
                                    "then": "Есть в наличии",
                                }
                            ],
                            "default": "Под заказ",
                        }
                    },
                }
            },
            {"$sort": {"quantity_in_stock": DESCENDING, "category": ASCENDING, "price": ASCENDING}},
            {
                "$project": {
                    "_id": 0,
                    "part_number": 1,
                    "part_name": 1,
                    "description": 1,
                    "category": 1,
                    "manufacturer": 1,
                    "price": 1,
                    "quantity_in_stock": 1,
                    "compatibility_notes": 1,
                    "availability": 1,
                }
            },
        ]
        try:
            results = list(self.db.part_compatibility.aggregate(pipeline))
            return results
        except Exception as e:
            print(f"Database error in search_parts: {e}")
            raise


    def get_categories_for_car(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить категории запчастей для автомобиля со статистикой"""
        find_car_pipeline = [
            {
                "$match": {
                    "name": {"$regex": car_model, "$options": "i"}
                }
            },
            {"$limit": 1},
        ]
        car_result = list(self.db.car_models.aggregate(find_car_pipeline))
        if not car_result:
            return []
        car_id = car_result[0]["id"]
        pipeline = [
            {"$match": {"car_model_id": car_id}},
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": "part_categories",
                    "localField": "part_info.category_id",
                    "foreignField": "id",
                    "as": "category_info",
                }
            },
            {
                "$addFields": {
                    "category_name": {"$arrayElemAt": ["$category_info.category_name", 0]},
                }
            },
            {
                "$group": {
                    "_id": {"$ifNull": ["$category_name", "Неизвестно"]},
                    "parts_count": {"$sum": 1},
                    "min_price": {"$min": "$part_info.price"},
                    "max_price": {"$max": "$part_info.price"},
                    "avg_price": {"$avg": "$part_info.price"},
                    "total_in_stock": {"$sum": "$part_info.quantity_in_stock"},
                }
            },
            {"$match": {"parts_count": {"$gt": 0}}},
            {"$sort": {"parts_count": DESCENDING}},
            {
                "$project": {
                    "_id": 0,
                    "category_name": "$_id",
                    "parts_count": 1,
                    "min_price": 1,
                    "max_price": 1,
                    "avg_price": {"$round": ["$avg_price", 2]},
                    "total_in_stock": 1,
                }
            },
        ]
        try:
            results = list(self.db.part_compatibility.aggregate(pipeline))
            return results
        except Exception as e:
            print(f"Database error in get_categories_for_car: {e}")
            raise


    def get_price_comparison(self, part_type: str) -> List[Dict[str, Any]]:
        """Сравнение цен на одинаковые типы запчастей для разных автомобилей"""
        part_pattern = f".*{part_type}.*"
        category_avg_pipeline = [
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": "part_categories",
                    "localField": "part_info.category_id",
                    "foreignField": "id",
                    "as": "category_info",
                }
            },
            {
                "$addFields": {
                    "category_name": {"$arrayElemAt": ["$category_info.category_name", 0]},
                }
            },
            {
                "$group": {
                    "_id": "$category_name",
                    "avg_price": {"$avg": "$part_info.price"},
                }
            },
        ]
        category_avgs = {}
        try:
            avg_results = list(self.db.part_compatibility.aggregate(category_avg_pipeline))
            for r in avg_results:
                category_avgs[r["_id"]] = r["avg_price"] or 0
        except Exception as e:
            print(f"Database error in get_price_comparison (avg): {e}")
            raise

        pipeline = [
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$match": {
                    "$or": [
                        {"part_info.name": {"$regex": part_pattern, "$options": "i"}},
                    ]
                }
            },
            {
                "$lookup": {
                    "from": "car_models",
                    "localField": "car_model_id",
                    "foreignField": "id",
                    "as": "car_model_info",
                }
            },
            {
                "$addFields": {
                    "car_model_name": {"$arrayElemAt": ["$car_model_info.name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "car_model_info.brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand_name": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "part_categories",
                    "localField": "part_info.category_id",
                    "foreignField": "id",
                    "as": "category_info",
                }
            },
            {
                "$addFields": {
                    "category_name": {"$arrayElemAt": ["$category_info.category_name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "part_manufacturers",
                    "localField": "part_info.manufacturer_id",
                    "foreignField": "id",
                    "as": "manufacturer_info",
                }
            },
            {
                "$addFields": {
                    "manufacturer_name": {"$arrayElemAt": ["$manufacturer_info.name", 0]},
                }
            },
            {
                "$addFields": {
                    "car_brand": "$brand_name",
                    "car_model": "$car_model_name",
                    "part_name": "$part_info.name",
                    "category": {"$ifNull": ["$category_name", "Неизвестно"]},
                    "manufacturer": {"$ifNull": ["$manufacturer_name", "Неизвестно"]},
                    "price": "$part_info.price",
                    "quantity_in_stock": "$part_info.quantity_in_stock",
                }
            },
            {"$sort": {"category": ASCENDING, "price": DESCENDING}},
            {
                "$project": {
                    "_id": 0,
                    "car_brand": 1,
                    "car_model": 1,
                    "part_name": 1,
                    "category": 1,
                    "manufacturer": 1,
                    "price": 1,
                    "quantity_in_stock": 1,
                }
            },
        ]
        try:
            results = list(self.db.part_compatibility.aggregate(pipeline))
            for item in results:
                cat = item.get("category", "")
                avg = category_avgs.get(cat, 0)
                if avg and item.get("price"):
                    item["percent_of_avg"] = round(item["price"] / avg * 100, 0)
                else:
                    item["percent_of_avg"] = None
            return results
        except Exception as e:
            print(f"Database error in get_price_comparison: {e}")
            raise


    def get_car_statistics(self, car_model: str) -> Dict[str, Any]:
        """Получить статистику по запчастям для автомобиля"""
        find_car_pipeline = [
            {
                "$match": {
                    "name": {"$regex": car_model, "$options": "i"}
                }
            },
            {"$limit": 1},
        ]
        car_result = list(self.db.car_models.aggregate(find_car_pipeline))
        if not car_result:
            return {}
        car_id = car_result[0]["id"]
        pipeline = [
            {"$match": {"car_model_id": car_id}},
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": "part_categories",
                    "localField": "part_info.category_id",
                    "foreignField": "id",
                    "as": "category_info",
                }
            },
            {
                "$addFields": {
                    "category_name": {"$arrayElemAt": ["$category_info.category_name", 0]},
                }
            },
            {
                "$group": {
                    "_id": None,
                    "total_parts": {"$addToSet": "$part_info.id"},
                    "categories_count": {"$addToSet": "$category_name"},
                    "total_in_stock": {"$sum": "$part_info.quantity_in_stock"},
                    "avg_price": {"$avg": "$part_info.price"},
                    "min_price": {"$min": "$part_info.price"},
                    "max_price": {"$max": "$part_info.price"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "total_parts": {"$size": {"$ifNull": ["$total_parts", []]}},
                    "categories_count": {"$size": {"$ifNull": ["$categories_count", []]}},
                    "total_in_stock": 1,
                    "avg_price": {"$round": ["$avg_price", 2]},
                    "min_price": 1,
                    "max_price": 1,
                }
            },
        ]
        try:
            results = list(self.db.part_compatibility.aggregate(pipeline))
            if not results:
                return {}
            result = results[0]
            detail_pipeline = [
                {"$match": {"car_model_id": car_id}},
                {
                    "$lookup": {
                        "from": "auto_parts",
                        "localField": "part_id",
                        "foreignField": "id",
                        "as": "part_info",
                    }
                },
                {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
                {
                    "$group": {
                        "_id": None,
                        "total_stock_value": {
                            "$sum": {
                                "$multiply": ["$part_info.price", "$part_info.quantity_in_stock"]
                            }
                        },
                    }
                },
            ]
            detail_results = list(self.db.part_compatibility.aggregate(detail_pipeline))
            if detail_results:
                result["total_stock_value"] = detail_results[0].get("total_stock_value", 0) or 0
            else:
                result["total_stock_value"] = 0
            return {
                "total_parts": result.get("total_parts", 0) or 0,
                "categories_count": result.get("categories_count", 0) or 0,
                "total_in_stock": result.get("total_in_stock", 0) or 0,
                "avg_price": result.get("avg_price", 0) or 0,
                "min_price": result.get("min_price", 0) or 0,
                "max_price": result.get("max_price", 0) or 0,
                "total_stock_value": result.get("total_stock_value", 0) or 0,
            }
        except Exception as e:
            print(f"Database error in get_car_statistics: {e}")
            raise


    def get_manufacturers_for_car(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить производителей запчастей для автомобиля"""
        find_car_pipeline = [
            {
                "$match": {
                    "name": {"$regex": car_model, "$options": "i"}
                }
            },
            {"$limit": 1},
        ]
        car_result = list(self.db.car_models.aggregate(find_car_pipeline))
        if not car_result:
            return []
        car_id = car_result[0]["id"]
        pipeline = [
            {"$match": {"car_model_id": car_id}},
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": "part_manufacturers",
                    "localField": "part_info.manufacturer_id",
                    "foreignField": "id",
                    "as": "manufacturer_info",
                }
            },
            {"$unwind": {"path": "$manufacturer_info", "preserveNullAndEmptyArrays": True}},
            {
                "$group": {
                    "_id": "$manufacturer_info.id",
                    "manufacturer": {"$first": "$manufacturer_info.name"},
                    "country": {"$first": "$manufacturer_info.country"},
                    "quality_rating": {"$first": "$manufacturer_info.quality_rating"},
                    "parts_count": {"$sum": 1},
                    "prices": {"$push": "$part_info.price"},
                }
            },
            {
                "$addFields": {
                    "avg_price": {"$avg": "$prices"},
                }
            },
            {"$sort": {"parts_count": DESCENDING}},
            {
                "$project": {
                    "_id": 0,
                    "manufacturer": 1,
                    "country": 1,
                    "quality_rating": 1,
                    "parts_count": 1,
                    "avg_price": {"$round": ["$avg_price", 2]},
                }
            },
        ]
        try:
            results = list(self.db.part_compatibility.aggregate(pipeline))
            return results
        except Exception as e:
            print(f"Database error in get_manufacturers_for_car: {e}")
            raise


    def get_body_parts(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить только кузовные детали для автомобиля"""
        find_car_pipeline = [
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand_name": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$match": {
                    "name": {"$regex": car_model, "$options": "i"}
                }
            },
            {"$limit": 1},
        ]
        car_result = list(self.db.car_models.aggregate(find_car_pipeline))
        if not car_result:
            return []
        car_id = car_result[0]["id"]
        body_keywords = [
            "фара", "бампер", "капот", "зеркало", "дверь", "крыло",
            "стекло", "крыша", "порог",
        ]
        pipeline = [
            {"$match": {"car_model_id": car_id}},
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": "part_categories",
                    "localField": "part_info.category_id",
                    "foreignField": "id",
                    "as": "category_info",
                }
            },
            {
                "$addFields": {
                    "category_name": {"$arrayElemAt": ["$category_info.category_name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "part_manufacturers",
                    "localField": "part_info.manufacturer_id",
                    "foreignField": "id",
                    "as": "manufacturer_info",
                }
            },
            {
                "$addFields": {
                    "manufacturer_name": {"$arrayElemAt": ["$manufacturer_info.name", 0]},
                }
            },
            {
                "$match": {
                    "$or": [
                        {"part_info.name": {"$regex": kw, "$options": "i"}} for kw in body_keywords
                    ]
                    + [
                        {"category_name": {"$regex": "кузов|body", "$options": "i"}},
                    ]
                }
            },
            {
                "$addFields": {
                    "part_number": "$part_info.part_number",
                    "part_name": "$part_info.name",
                    "description": "$part_info.description",
                    "manufacturer": {"$ifNull": ["$manufacturer_name", "Неизвестно"]},
                    "price": "$part_info.price",
                    "quantity_in_stock": "$part_info.quantity_in_stock",
                    "compatibility_notes": {
                        "$ifNull": ["$compatibility_notes", "Нет информации"]
                    },
                    "installation_complexity": {
                        "$ifNull": ["$installation_complexity", 2]
                    },
                    "category": {"$ifNull": ["$category_name", "Неизвестно"]},
                }
            },
            {"$sort": {"price": ASCENDING}},
            {
                "$project": {
                    "_id": 0,
                    "part_number": 1,
                    "part_name": 1,
                    "description": 1,
                    "manufacturer": 1,
                    "price": 1,
                    "quantity_in_stock": 1,
                    "compatibility_notes": 1,
                    "installation_complexity": 1,
                    "category": 1,
                }
            },
        ]
        try:
            results = list(self.db.part_compatibility.aggregate(pipeline))
            print(f"DEBUG: Found {len(results)} body parts for {car_model}")
            return results
        except Exception as e:
            print(f"ERROR in get_body_parts: {e}")
            raise


    def get_consumables(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить расходники для ТО автомобиля"""
        find_car_pipeline = [
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand_name": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$match": {
                    "name": {"$regex": car_model, "$options": "i"}
                }
            },
            {"$limit": 1},
        ]
        car_result = list(self.db.car_models.aggregate(find_car_pipeline))
        if not car_result:
            return []
        car_doc = car_result[0]
        car_id = car_doc["id"]
        car_brand = car_doc.get("brand_name") or ""
        car_name = car_doc.get("name", car_model)
        car_years = car_doc.get("production_years", "")

        pipeline = [
            {"$match": {"car_model_id": car_id}},
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "part_id",
                    "foreignField": "id",
                    "as": "part_info",
                }
            },
            {"$unwind": {"path": "$part_info", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": "part_categories",
                    "localField": "part_info.category_id",
                    "foreignField": "id",
                    "as": "category_info",
                }
            },
            {
                "$addFields": {
                    "category_name": {"$arrayElemAt": ["$category_info.category_name", 0]},
                }
            },
            {"$match": {"category_name": "Детали для ТО"}},
            {
                "$lookup": {
                    "from": "part_manufacturers",
                    "localField": "part_info.manufacturer_id",
                    "foreignField": "id",
                    "as": "manufacturer_info",
                }
            },
            {
                "$addFields": {
                    "manufacturer_name": {"$arrayElemAt": ["$manufacturer_info.name", 0]},
                }
            },
            {
                "$addFields": {
                    "id": "$part_info.id",
                    "part_number": "$part_info.part_number",
                    "part_name": "$part_info.name",
                    "description": "$part_info.description",
                    "category": {"$ifNull": ["$category_name", "Неизвестно"]},
                    "manufacturer": {"$ifNull": ["$manufacturer_name", "Неизвестно"]},
                    "price": "$part_info.price",
                    "quantity_in_stock": "$part_info.quantity_in_stock",
                    "compatibility_notes": {
                        "$ifNull": ["$compatibility_notes", "Стандартная замена при ТО"]
                    },
                    "installation_complexity": {
                        "$ifNull": ["$installation_complexity", 1]
                    },
                    "car_brand": car_brand,
                    "car_model": car_name,
                    "production_years": car_years,
                    "consumable_type": {
                        "$switch": {
                            "branches": [
                                {
                                    "case": {
                                        "$or": [
                                            {"$regexMatch": {"input": {"$toLower": "$part_info.name"}, "regex": "масло|жидкость"}},
                                        ]
                                    },
                                    "then": "Жидкости",
                                },
                                {
                                    "case": {
                                        "$or": [
                                            {"$regexMatch": {"input": {"$toLower": "$part_info.name"}, "regex": "фильтр"}},
                                        ]
                                    },
                                    "then": "Фильтры",
                                },
                                {
                                    "case": {
                                        "$or": [
                                            {"$regexMatch": {"input": {"$toLower": "$part_info.name"}, "regex": "свеч"}},
                                        ]
                                    },
                                    "then": "Свечи",
                                },
                            ],
                            "default": "Другие расходники",
                        }
                    },
                }
            },
            {"$sort": {"consumable_type": ASCENDING, "price": ASCENDING}},
            {
                "$project": {
                    "_id": 0,
                    "id": 1,
                    "part_number": 1,
                    "part_name": 1,
                    "description": 1,
                    "category": 1,
                    "manufacturer": 1,
                    "price": 1,
                    "quantity_in_stock": 1,
                    "compatibility_notes": 1,
                    "installation_complexity": 1,
                    "car_brand": 1,
                    "car_model": 1,
                    "production_years": 1,
                    "consumable_type": 1,
                }
            },
        ]
        try:
            results = list(self.db.part_compatibility.aggregate(pipeline))
            return results
        except Exception as e:
            print(f"Database error in get_consumables: {e}")
            raise


    def get_cars_with_most_expensive_parts(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Получить автомобили с самыми дорогими запчастями"""
        pipeline = [
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand_name": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "part_compatibility",
                    "localField": "id",
                    "foreignField": "car_model_id",
                    "as": "compatibility",
                }
            },
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "compatibility.part_id",
                    "foreignField": "id",
                    "as": "parts",
                }
            },
            {
                "$addFields": {
                    "parts_count": {"$size": {"$ifNull": ["$parts", []]}},
                    "prices": {
                        "$map": {
                            "input": {"$ifNull": ["$parts", []]},
                            "as": "p",
                            "in": "$$p.price",
                        }
                    },
                }
            },
            {"$match": {"parts_count": {"$gt": 0}}},
            {
                "$addFields": {
                    "avg_price": {
                        "$avg": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                    "max_price": {
                        "$max": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                    "min_price": {
                        "$min": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                }
            },
            {"$sort": {"max_price": DESCENDING, "avg_price": DESCENDING}},
            {"$limit": limit},
            {
                "$project": {
                    "_id": 0,
                    "brand": "$brand_name",
                    "model": "$name",
                    "production_years": 1,
                    "parts_count": 1,
                    "avg_price": {"$round": ["$avg_price", 2]},
                    "max_price": 1,
                    "min_price": 1,
                }
            },
        ]
        try:
            results = list(self.db.car_models.aggregate(pipeline))
            return results
        except Exception as e:
            print(f"Database error in get_cars_with_most_expensive_parts: {e}")
            raise


    def get_cars_with_cheapest_parts(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Получить автомобили с самыми дешевыми запчастями"""
        pipeline = [
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand_name": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$lookup": {
                    "from": "part_compatibility",
                    "localField": "id",
                    "foreignField": "car_model_id",
                    "as": "compatibility",
                }
            },
            {
                "$lookup": {
                    "from": "auto_parts",
                    "localField": "compatibility.part_id",
                    "foreignField": "id",
                    "as": "parts",
                }
            },
            {
                "$addFields": {
                    "parts_count": {"$size": {"$ifNull": ["$parts", []]}},
                    "prices": {
                        "$map": {
                            "input": {"$ifNull": ["$parts", []]},
                            "as": "p",
                            "in": "$$p.price",
                        }
                    },
                    "in_stock": {
                        "$map": {
                            "input": {"$ifNull": ["$parts", []]},
                            "as": "p",
                            "in": "$$p.quantity_in_stock",
                        }
                    },
                }
            },
            {"$match": {"parts_count": {"$gt": 0}}},
            {
                "$addFields": {
                    "avg_price": {
                        "$avg": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                    "max_price": {
                        "$max": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                    "min_price": {
                        "$min": {
                            "$filter": {
                                "input": "$prices",
                                "as": "p",
                                "cond": {"$ne": ["$$p", None]},
                            }
                        }
                    },
                }
            },
            {"$sort": {"min_price": ASCENDING, "avg_price": ASCENDING}},
            {"$limit": limit},
            {
                "$project": {
                    "_id": 0,
                    "brand": "$brand_name",
                    "model": "$name",
                    "production_years": 1,
                    "parts_count": 1,
                    "avg_price": {"$round": ["$avg_price", 2]},
                    "max_price": 1,
                    "min_price": 1,
                }
            },
        ]
        try:
            results = list(self.db.car_models.aggregate(pipeline))
            return results
        except Exception as e:
            print(f"Database error in get_cars_with_cheapest_parts: {e}")
            raise

    # === Методы для вставки данных ===

    def _get_next_id(self, collection_name: str) -> int:
        """Генерировать следующий числовой id для коллекции"""
        last = list(self.db[collection_name].find({}, {"id": 1}).sort("id", -1).limit(1))
        if last:
            return last[0]["id"] + 1
        return 1

    def insert_car_brand(self, name: str, country: str = "") -> str:
        """Добавить бренд автомобиля"""
        doc = {
            "id": self._get_next_id("car_brands"),
            "name": name,
            "country": country,
        }
        result = self.db.car_brands.insert_one(doc)
        return str(result.inserted_id)

    def insert_car_model(self, brand_id: int, name: str, production_years: str = "") -> str:
        """Добавить модель автомобиля"""
        doc = {
            "id": self._get_next_id("car_models"),
            "brand_id": brand_id,
            "name": name,
            "production_years": production_years,
        }
        result = self.db.car_models.insert_one(doc)
        return str(result.inserted_id)

    def insert_part_category(self, category_name: str, description: str = "") -> str:
        """Добавить категорию запчастей"""
        doc = {
            "id": self._get_next_id("part_categories"),
            "category_name": category_name,
            "description": description,
        }
        result = self.db.part_categories.insert_one(doc)
        return str(result.inserted_id)

    def insert_part_manufacturer(self, name: str, country: str = "", quality_rating: int = 0) -> str:
        """Добавить производителя запчастей"""
        doc = {
            "id": self._get_next_id("part_manufacturers"),
            "name": name,
            "country": country,
            "quality_rating": quality_rating,
        }
        result = self.db.part_manufacturers.insert_one(doc)
        return str(result.inserted_id)

    def insert_auto_part(self, part_number: str, name: str, description: str,
                         category_id: int, manufacturer_id: int, price: float,
                         quantity_in_stock: int = 0) -> str:
        """Добавить запчасть"""
        doc = {
            "id": self._get_next_id("auto_parts"),
            "part_number": part_number,
            "name": name,
            "description": description,
            "category_id": category_id,
            "manufacturer_id": manufacturer_id,
            "price": price,
            "quantity_in_stock": quantity_in_stock,
        }
        result = self.db.auto_parts.insert_one(doc)
        return str(result.inserted_id)

    def insert_part_compatibility(self, part_id: int, car_model_id: int,
                                  compatibility_notes: str = "",
                                  installation_complexity: int = 2) -> str:
        """Добавить совместимость запчасти с автомобилем"""
        doc = {
            "id": self._get_next_id("part_compatibility"),
            "part_id": part_id,
            "car_model_id": car_model_id,
            "compatibility_notes": compatibility_notes,
            "installation_complexity": installation_complexity,
        }
        result = self.db.part_compatibility.insert_one(doc)
        return str(result.inserted_id)

    def update_car_brand(self, brand_id: int, name: str = None, country: str = None) -> bool:
        update_fields = {}
        if name is not None:
            update_fields["name"] = name
        if country is not None:
            update_fields["country"] = country
        if not update_fields:
            return False
        result = self.db.car_brands.update_one({"id": brand_id}, {"$set": update_fields})
        return result.modified_count > 0

    def update_car_model(self, model_id: int, brand_id: int = None, name: str = None,
                         production_years: str = None) -> bool:
        update_fields = {}
        if brand_id is not None:
            update_fields["brand_id"] = brand_id
        if name is not None:
            update_fields["name"] = name
        if production_years is not None:
            update_fields["production_years"] = production_years
        if not update_fields:
            return False
        result = self.db.car_models.update_one({"id": model_id}, {"$set": update_fields})
        return result.modified_count > 0

    def update_part_category(self, category_id: int, category_name: str = None,
                             description: str = None) -> bool:
        update_fields = {}
        if category_name is not None:
            update_fields["category_name"] = category_name
        if description is not None:
            update_fields["description"] = description
        if not update_fields:
            return False
        result = self.db.part_categories.update_one({"id": category_id}, {"$set": update_fields})
        return result.modified_count > 0

    def update_part_manufacturer(self, manufacturer_id: int, name: str = None,
                                 country: str = None, quality_rating: int = None) -> bool:
        update_fields = {}
        if name is not None:
            update_fields["name"] = name
        if country is not None:
            update_fields["country"] = country
        if quality_rating is not None:
            update_fields["quality_rating"] = quality_rating
        if not update_fields:
            return False
        result = self.db.part_manufacturers.update_one({"id": manufacturer_id}, {"$set": update_fields})
        return result.modified_count > 0

    def update_auto_part(self, part_id: int, part_number: str = None, name: str = None,
                         description: str = None, category_id: int = None,
                         manufacturer_id: int = None, price: float = None,
                         quantity_in_stock: int = None) -> bool:
        update_fields = {}
        if part_number is not None:
            update_fields["part_number"] = part_number
        if name is not None:
            update_fields["name"] = name
        if description is not None:
            update_fields["description"] = description
        if category_id is not None:
            update_fields["category_id"] = category_id
        if manufacturer_id is not None:
            update_fields["manufacturer_id"] = manufacturer_id
        if price is not None:
            update_fields["price"] = price
        if quantity_in_stock is not None:
            update_fields["quantity_in_stock"] = quantity_in_stock
        if not update_fields:
            return False
        result = self.db.auto_parts.update_one({"id": part_id}, {"$set": update_fields})
        return result.modified_count > 0

    def update_part_compatibility(self, compatibility_id: int, part_id: int = None,
                                  car_model_id: int = None, compatibility_notes: str = None,
                                  installation_complexity: int = None) -> bool:
        update_fields = {}
        if part_id is not None:
            update_fields["part_id"] = part_id
        if car_model_id is not None:
            update_fields["car_model_id"] = car_model_id
        if compatibility_notes is not None:
            update_fields["compatibility_notes"] = compatibility_notes
        if installation_complexity is not None:
            update_fields["installation_complexity"] = installation_complexity
        if not update_fields:
            return False
        result = self.db.part_compatibility.update_one(
            {"id": compatibility_id}, {"$set": update_fields}
        )
        return result.modified_count > 0

    def get_car_brands(self) -> List[Dict[str, Any]]:
        """Получить все бренды автомобилей"""
        try:
            results = list(self.db.car_brands.find({}, {"_id": 0}))
            return results
        except Exception as e:
            print(f"Database error in get_car_brands: {e}")
            raise

    def get_part_categories(self) -> List[Dict[str, Any]]:
        """Получить все категории запчастей"""
        try:
            results = list(self.db.part_categories.find({}, {"_id": 0}))
            return results
        except Exception as e:
            print(f"Database error in get_part_categories: {e}")
            raise

    def get_part_manufacturers(self) -> List[Dict[str, Any]]:
        """Получить всех производителей запчастей"""
        try:
            results = list(self.db.part_manufacturers.find({}, {"_id": 0}))
            return results
        except Exception as e:
            print(f"Database error in get_part_manufacturers: {e}")
            raise

    def get_car_models(self) -> List[Dict[str, Any]]:
        """Получить все модели автомобилей с названием бренда"""
        pipeline = [
            {
                "$lookup": {
                    "from": "car_brands",
                    "localField": "brand_id",
                    "foreignField": "id",
                    "as": "brand_info",
                }
            },
            {
                "$addFields": {
                    "brand": {"$arrayElemAt": ["$brand_info.name", 0]},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "id": 1,
                    "brand_id": 1,
                    "name": 1,
                    "production_years": 1,
                    "brand": 1,
                }
            },
        ]
        try:
            results = list(self.db.car_models.aggregate(pipeline))
            return results
        except Exception as e:
            print(f"Database error in get_car_models: {e}")
            raise

    def get_auto_parts(self) -> List[Dict[str, Any]]:
        """Получить все запчасти"""
        try:
            results = list(self.db.auto_parts.find({}, {"_id": 0}))
            return results
        except Exception as e:
            print(f"Database error in get_auto_parts: {e}")
            raise

    def delete_car_brand(self, brand_id: int) -> bool:
        """Удалить бренд автомобиля"""
        result = self.db.car_brands.delete_one({"id": brand_id})
        return result.deleted_count > 0

    def delete_car_model(self, model_id: int) -> bool:
        """Удалить модель автомобиля"""
        result = self.db.car_models.delete_one({"id": model_id})
        return result.deleted_count > 0

    def delete_part_category(self, category_id: int) -> bool:
        """Удалить категорию запчастей"""
        result = self.db.part_categories.delete_one({"id": category_id})
        return result.deleted_count > 0

    def delete_part_manufacturer(self, manufacturer_id: int) -> bool:
        """Удалить производителя запчастей"""
        result = self.db.part_manufacturers.delete_one({"id": manufacturer_id})
        return result.deleted_count > 0

    def delete_auto_part(self, part_id: int) -> bool:
        """Удалить запчасть"""
        result = self.db.auto_parts.delete_one({"id": part_id})
        return result.deleted_count > 0

    def delete_part_compatibility(self, compatibility_id: int) -> bool:
        """Удалить запись о совместимости запчасти"""
        result = self.db.part_compatibility.delete_one({"id": compatibility_id})
        return result.deleted_count > 0
