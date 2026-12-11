from fastapi import FastAPI, HTTPException, Query, Request, Path
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from typing import List, Optional, Dict, Any
import database
import models
from datetime import datetime
import os
import json
import webview
import time
import threading
# uvicorn main:app --reload

app = FastAPI(
    title="Auto Parts Comparison API",
    description="API для сравнения цен на автозапчасти для разных автомобилей",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Монтируем статические файлы
app.mount("/static", StaticFiles(directory="static"), name="static")

# Инициализация базы данных
db = database.Database()

# Функция для загрузки HTML шаблона
def load_html_template():
    """Загрузить HTML шаблон из файла"""
    template_path = os.path.join("templates", "index.html")
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        # Возвращаем минимальный HTML если файл не найден
        return """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Auto Parts Comparison</title>
            <style>
                body { font-family: Arial, sans-serif; padding: 40px; text-align: center; }
                h1 { color: #333; }
                .error { color: red; }
            </style>
        </head>
        <body>
            <h1>Auto Parts Comparison API</h1>
            <p class="error">Ошибка: файл шаблона не найден</p>
            <p>Пожалуйста, создайте файл templates/index.html</p>
        </body>
        </html>
        """

@app.get("/", response_class=HTMLResponse, summary="Главная страница")
async def root():
    """Главная страница с пользовательским интерфейсом"""
    html_content = load_html_template()
    return HTMLResponse(content=html_content, status_code=200)

@app.get("/health", summary="Состояние системы")
async def health_check():
    """Проверка состояния API и базы данных"""
    try:
        # Проверяем здоровье базы данных
        db_health = db.check_database_health()
        
        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "api_version": "2.0.0",
            "database": db_health
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "timestamp": datetime.now().isoformat(),
            "error": str(e)
        }

@app.get("/models", response_model=models.CarModelsResponse, summary="Все модели автомобилей")
async def get_all_models():
    """Получить список всех доступных моделей автомобилей с запчастями"""
    try:
        models_data = db.get_available_car_models()
        
        if not models_data:
            raise HTTPException(status_code=404, detail="Модели автомобилей не найдены")
        
        return models.CarModelsResponse(models=models_data)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении моделей: {str(e)}")

@app.get("/parts/{car_model}", response_model=models.CarPartsResponse, summary="Все запчасти для автомобиля")
async def get_parts_by_car_model(
    car_model: str,
    category: Optional[str] = Query(None, description="Фильтр по категории запчастей"),
    debug: bool = Query(False, description="Включить режим отладки")
):
    """
    Получить все запчасти для указанной модели автомобиля
    """
    try:
        if debug:
            print(f"DEBUG API: Запрос запчастей для модели: '{car_model}'")
        
        # Получаем данные из базы
        parts_data = db.get_parts_by_car_model(car_model)
        
        if debug:
            print(f"DEBUG API: Найдено записей: {len(parts_data)}")
        
        if not parts_data:
            # Попробуем найти похожие модели
            try:
                similar_models = list(db.db.car_models.aggregate([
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
                                {"name": {"$regex": car_model, "$options": "i"}},
                            ]
                        }
                    },
                    {"$limit": 5},
                ]))
                suggestions = [f"{m.get('brand_name', '')} {m.get('name', '')}" for m in similar_models]
                
                raise HTTPException(
                    status_code=404,
                    detail={
                        "message": f"Запчасти для модели '{car_model}' не найдены",
                        "suggestions": suggestions,
                        "available_models_url": "/models"
                    }
                )
            except:
                raise HTTPException(
                    status_code=404,
                    detail=f"Запчасти для модели '{car_model}' не найдены. Проверьте правильность написания."
                )
        
        # Фильтруем по категории если нужно
        if category:
            filtered_parts = [p for p in parts_data if p.get('category', '').lower() == category.lower()]
            if not filtered_parts:
                raise HTTPException(
                    status_code=404,
                    detail=f"Нет запчастей категории '{category}' для модели '{car_model}'"
                )
            parts_data = filtered_parts
        
        # Получаем категории для статистики
   
        
        # Формируем ответ
        first_part = parts_data[0]
        
        response_data = {
            "car_brand": first_part.get('car_brand', ''),
            "car_model": first_part.get('car_model', car_model),
            "production_years": first_part.get('production_years', ''),
            "parts": parts_data,
            "total_parts": len(parts_data),
            "parts_in_stock": sum(1 for part in parts_data if part.get('quantity_in_stock', 0) > 0),
            "total_price_range": f"{min(part.get('price', 0) for part in parts_data):.2f} - {max(part.get('price', 0) for part in parts_data):.2f} руб.",
            "categories_count": len(set(part.get('category', '') for part in parts_data if part.get('category')))
        }
        
        if debug:
            print(f"DEBUG API: Ответ сформирован: {response_data['total_parts']} запчастей")
        
        return models.CarPartsResponse(**response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Ошибка при получении запчастей: {str(e)}"
        print(f"ERROR in /parts/{car_model}: {error_msg}")
        raise HTTPException(status_code=500, detail=error_msg)

@app.get("/body-parts/{car_model}", summary="Кузовные детали (упрощенный)")
async def get_body_parts_simple(car_model: str):
    """Упрощенный поиск кузовных деталей"""
    try:
        # Сначала получим ВСЕ запчасти
        all_parts = db.get_parts_by_car_model(car_model)
        
        if not all_parts:
            raise HTTPException(
                status_code=404,
                detail=f"Запчасти для модели '{car_model}' не найдены"
            )
        
        # Отфильтруем кузовные детали по названию
        body_keywords = [
            'фара', 'бампер', 'капот', 'зеркало', 'дверь', 'крыло', 
            'стекло', 'крыша', 'порог', 'молдинг', 'решётка', 'спойлер'
        ]
        
        body_parts = []
        for part in all_parts:
            part_name = (part.get('part_name', '') or '').lower()
            part_category = (part.get('category', '') or '').lower()
            part_description = (part.get('description', '') or '').lower()
            
            # Проверяем по ключевым словам
            is_body_part = any(
                keyword in part_name or 
                keyword in part_category or 
                keyword in part_description 
                for keyword in body_keywords
            )
            
            # Также проверяем по категории
            if 'кузов' in part_category or 'body' in part_category:
                is_body_part = True
            
            if is_body_part:
                body_parts.append(part)
        
        print(f"DEBUG: Found {len(body_parts)} body parts from {len(all_parts)} total parts")
        
        return {
            "car_model": car_model,
            "body_parts": body_parts,
            "count": len(body_parts),
            "total_parts": len(all_parts),
            "percentage": f"{(len(body_parts) / len(all_parts) * 100):.1f}% от всех запчастей"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")
@app.get("/consumables/{car_model}", summary="Расходники для ТО")
async def get_consumables(car_model: str):
    """Получить расходники для технического обслуживания (масла, фильтры, свечи)"""
    try:
        consumables = db.get_consumables(car_model)
        
        if not consumables:
            raise HTTPException(
                status_code=404,
                detail=f"Расходники для модели '{car_model}' не найдены"
            )
        
        return {
            "car_model": car_model,
            "consumables": consumables,
            "count": len(consumables),
            "categories": list(set(part.get('category', '') for part in consumables))
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении расходников: {str(e)}")

@app.get("/statistics/{car_model}", response_model=models.CarStatistics, summary="Статистика по автомобилю")
async def get_car_statistics(car_model: str):
    """Получить статистику по запчастям для автомобиля"""
    try:
        statistics = db.get_car_statistics(car_model)
        
        if not statistics or statistics.get('total_parts', 0) == 0:
            raise HTTPException(
                status_code=404,
                detail=f"Статистика для модели '{car_model}' не найдена"
            )
        
        return models.CarStatistics(**statistics)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении статистики: {str(e)}")

@app.get("/manufacturers/{car_model}", summary="Производители запчастей для автомобиля")
async def get_manufacturers(car_model: str):
    """Получить производителей запчастей для автомобиля"""
    try:
        manufacturers = db.get_manufacturers_for_car(car_model)
        
        if not manufacturers:
            raise HTTPException(
                status_code=404,
                detail=f"Производители запчастей для модели '{car_model}' не найдены"
            )
        
        return {
            "car_model": car_model,
            "manufacturers": manufacturers,
            "count": len(manufacturers),
            "countries": list(set(m.get('country', '') for m in manufacturers if m.get('country')))
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении производителей: {str(e)}")




@app.get("/price-comparison/{part_type}", summary="Сравнение цен на запчасти")
async def get_price_comparison(part_type: str):
    """Сравнение цен на одинаковые типы запчастей для разных автомобилей"""
    try:
        comparison = db.get_price_comparison(part_type)
        
        if not comparison:
            raise HTTPException(
                status_code=404,
                detail=f"Сравнение цен для типа '{part_type}' не найдено"
            )
        
        # Рассчитываем среднюю цену
        prices = [item.get('price', 0) for item in comparison if item.get('price')]
        avg_price = sum(prices) / len(prices) if prices else 0
        
        return {
            "part_type": part_type,
            "items": comparison,
            "average_price": round(avg_price, 2),
            "car_count": len(set(f"{item.get('car_brand')} {item.get('car_model')}" for item in comparison))
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при сравнении цен: {str(e)}")

@app.get("/compare/{car_model1}/{car_model2}", summary="Сравнение двух автомобилей")
async def compare_cars(car_model1: str, car_model2: str):
    """Сравнение запчастей для двух автомобилей"""
    try:
        # Получаем запчасти для обоих автомобилей
        parts1 = db.get_parts_by_car_model(car_model1)
        parts2 = db.get_parts_by_car_model(car_model2)
        
        if not parts1 and not parts2:
            raise HTTPException(
                status_code=404,
                detail=f"Запчасти для обоих автомобилей не найдены"
            )
        
        # Получаем статистику для обоих автомобилей
        stats1 = db.get_car_statistics(car_model1)
        stats2 = db.get_car_statistics(car_model2)
        
        # Находим общие категории
        categories1 = set(part.get('category', '') for part in parts1 if part.get('category'))
        categories2 = set(part.get('category', '') for part in parts2 if part.get('category'))
        common_categories = list(categories1.intersection(categories2))
        
        # Находим самые дорогие запчасти в общих категориях
        expensive_common = []
        for category in common_categories:
            cat_parts1 = [p for p in parts1 if p.get('category') == category]
            cat_parts2 = [p for p in parts2 if p.get('category') == category]
            
            if cat_parts1 and cat_parts2:
                max_price1 = max(p.get('price', 0) for p in cat_parts1)
                max_price2 = max(p.get('price', 0) for p in cat_parts2)
                
                expensive_common.append({
                    "category": category,
                    f"{car_model1}_max_price": max_price1,
                    f"{car_model2}_max_price": max_price2,
                    "price_difference": abs(max_price1 - max_price2),
                    "more_expensive": car_model1 if max_price1 > max_price2 else car_model2
                })
        
        return {
            "comparison": {
                "car1": {
                    "model": car_model1,
                    "stats": stats1,
                    "parts_count": len(parts1),
                    "categories_count": len(categories1)
                },
                "car2": {
                    "model": car_model2,
                    "stats": stats2,
                    "parts_count": len(parts2),
                    "categories_count": len(categories2)
                }
            },
            "summary": {
                "common_categories": common_categories,
                "common_categories_count": len(common_categories),
                "expensive_common_parts": expensive_common,
                "avg_price_car1": stats1.get('avg_price', 0),
                "avg_price_car2": stats2.get('avg_price', 0),
                "price_difference_avg": abs(stats1.get('avg_price', 0) - stats2.get('avg_price', 0)),
                "cheaper_on_avg": car_model1 if stats1.get('avg_price', 0) < stats2.get('avg_price', 0) else car_model2
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при сравнении автомобилей: {str(e)}")

@app.get("/search", summary="Поиск запчастей")
async def search_parts(
    car_model: str = Query(..., description="Модель автомобиля"),
    q: str = Query(..., description="Поисковый запрос")
):
    """Поиск запчастей по названию, описанию или артикулу"""
    try:
        results = db.search_parts(car_model, q)
        
        if not results:
            raise HTTPException(
                status_code=404,
                detail=f"По запросу '{q}' для модели '{car_model}' ничего не найдено"
            )
        
        return {
            "search_query": q,
            "car_model": car_model,
            "results": results,
            "count": len(results),
            "categories_found": list(set(item.get('category', '') for item in results if item.get('category')))
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при поиске: {str(e)}")


@app.get("/cars/expensive", summary="Автомобили с самыми дорогими запчастями")
async def get_cars_with_expensive_parts(
    limit: int = Query(10, description="Количество автомобилей", ge=1, le=50)
):
    """Получить автомобили с самыми дорогими запчастями"""
    try:
        cars = db.get_cars_with_most_expensive_parts(limit)
        
        if not cars:
            raise HTTPException(
                status_code=404,
                detail="Не найдено автомобилей с запчастями"
            )
        
        return {
            "cars": cars,
            "count": len(cars),
            "note": "Список автомобилей с самыми дорогими запчастями"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении автомобилей: {str(e)}")

@app.get("/cars/cheapest", summary="Автомобили с самыми дешевыми запчастями")
async def get_cars_with_cheapest_parts(
    limit: int = Query(10, description="Количество автомобилей", ge=1, le=50)
):
    """Получить автомобили с самыми дешевыми запчастями"""
    try:
        cars = db.get_cars_with_cheapest_parts(limit)
        
        if not cars:
            raise HTTPException(
                status_code=404,
                detail="Не найдено автомобилей с запчастями"
            )
        
        return {
            "cars": cars,
            "count": len(cars),
            "note": "Список автомобилей с самыми дешевыми запчастями"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении автомобилей: {str(e)}")

@app.get("/consumables/{car_model}", summary="Расходники для ТО")
async def get_consumables(car_model: str):
    """Получить расходники для технического обслуживания автомобиля"""
    try:
        consumables = db.get_consumables_for_car(car_model)
        
        if not consumables:
            raise HTTPException(
                status_code=404,
                detail={
                    "message": f"Расходники для ТО модели '{car_model}' не найдены",
                    "suggestion": "Проверьте правильность написания модели",
                    "available_models": "/models"
                }
            )
        
        # Группируем по типу расходника
        grouped_by_type = {}
        for item in consumables:
            consumable_type = item.get('consumable_type', 'Другие')
            if consumable_type not in grouped_by_type:
                grouped_by_type[consumable_type] = []
            grouped_by_type[consumable_type].append(item)
        
        # Рассчитываем статистику
        total_price = sum(item.get('price', 0) for item in consumables)
        avg_price = total_price / len(consumables) if consumables else 0
        
        return {
            "car_brand": consumables[0].get('car_brand', ''),
            "car_model": consumables[0].get('car_model', car_model),
            "production_years": consumables[0].get('production_years', ''),
            "consumables": consumables,
            "grouped_by_type": grouped_by_type,
            "statistics": {
                "total_items": len(consumables),
                "total_price": round(total_price, 2),
                "average_price": round(avg_price, 2),
                "types_count": len(grouped_by_type),
                "types": list(grouped_by_type.keys())
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении расходников: {str(e)}")


@app.get("/add_parts/", response_class=HTMLResponse, summary="Интерфейс добавления данных")
async def add_parts_page():
    """Страница с формами для добавления автомобилей и запчастей"""
    template_path = os.path.join("templates", "add_parts.html")
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read(), status_code=200)
    except FileNotFoundError:
        return HTMLResponse(content="""
        <!DOCTYPE html>
        <html>
        <head><title>Add Parts</title></head>
        <body>
        <h1>Ошибка: файл templates/add_parts.html не найден</h1>
        <p><a href="/">На главную</a></p>
        </body>
        </html>
        """, status_code=404)


@app.get("/api/car_brands", summary="Список брендов для выпадающего списка")
async def api_get_car_brands():
    try:
        return db.get_car_brands()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/part_categories", summary="Список категорий для выпадающего списка")
async def api_get_part_categories():
    try:
        return db.get_part_categories()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/part_manufacturers", summary="Список производителей для выпадающего списка")
async def api_get_part_manufacturers():
    try:
        return db.get_part_manufacturers()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/car_models", summary="Список моделей для выпадающего списка")
async def api_get_car_models():
    try:
        return db.get_car_models()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/auto_parts", summary="Список запчастей для выпадающего списка")
async def api_get_auto_parts():
    try:
        return db.get_auto_parts()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/car_brands", summary="Добавить бренд автомобиля")
async def add_car_brand(brand: Dict[str, Any]):
    try:
        name = brand.get("name", "")
        country = brand.get("country", "")
        if not name:
            raise HTTPException(status_code=400, detail="Название бренда обязательно")
        doc_id = db.insert_car_brand(name, country)
        return {"status": "ok", "id": doc_id, "message": f"Бренд '{name}' добавлен"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.post("/api/car_models", summary="Добавить модель автомобиля")
async def add_car_model(model: Dict[str, Any]):
    try:
        brand_id = int(model.get("brand_id", 0))
        name = model.get("name", "")
        production_years = model.get("production_years", "")
        if not name:
            raise HTTPException(status_code=400, detail="Название модели обязательно")
        doc_id = db.insert_car_model(brand_id, name, production_years)
        return {"status": "ok", "id": doc_id, "message": f"Модель '{name}' добавлена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.post("/api/part_categories", summary="Добавить категорию запчастей")
async def add_part_category(category: Dict[str, Any]):
    try:
        category_name = category.get("category_name", "")
        description = category.get("description", "")
        if not category_name:
            raise HTTPException(status_code=400, detail="Название категории обязательно")
        doc_id = db.insert_part_category(category_name, description)
        return {"status": "ok", "id": doc_id, "message": f"Категория '{category_name}' добавлена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.post("/api/part_manufacturers", summary="Добавить производителя запчастей")
async def add_part_manufacturer(manufacturer: Dict[str, Any]):
    try:
        name = manufacturer.get("name", "")
        country = manufacturer.get("country", "")
        quality_rating = int(manufacturer.get("quality_rating", 0))
        if not name:
            raise HTTPException(status_code=400, detail="Название производителя обязательно")
        doc_id = db.insert_part_manufacturer(name, country, quality_rating)
        return {"status": "ok", "id": doc_id, "message": f"Производитель '{name}' добавлен"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.post("/api/auto_parts", summary="Добавить запчасть")
async def add_auto_part(part: Dict[str, Any]):
    try:
        part_number = part.get("part_number", "")
        name = part.get("name", "")
        description = part.get("description", "")
        category_id = int(part.get("category_id", 0))
        manufacturer_id = int(part.get("manufacturer_id", 0))
        price = float(part.get("price", 0))
        quantity_in_stock = int(part.get("quantity_in_stock", 0))
        if not part_number or not name:
            raise HTTPException(status_code=400, detail="Артикул и название обязательны")
        doc_id = db.insert_auto_part(part_number, name, description, category_id,
                                     manufacturer_id, price, quantity_in_stock)
        return {"status": "ok", "id": doc_id, "message": f"Запчасть '{name}' добавлена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.post("/api/part_compatibility", summary="Добавить совместимость запчасти")
async def add_part_compatibility(comp: Dict[str, Any]):
    try:
        part_id = int(comp.get("part_id", 0))
        car_model_id = int(comp.get("car_model_id", 0))
        compatibility_notes = comp.get("compatibility_notes", "")
        installation_complexity = int(comp.get("installation_complexity", 2))
        if part_id == 0 or car_model_id == 0:
            raise HTTPException(status_code=400, detail="part_id и car_model_id обязательны")
        doc_id = db.insert_part_compatibility(part_id, car_model_id,
                                              compatibility_notes, installation_complexity)
        return {"status": "ok", "id": doc_id, "message": "Совместимость добавлена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.put("/api/car_brands/{brand_id}", summary="Обновить бренд автомобиля")
async def put_car_brand(brand_id: int, brand: Dict[str, Any]):
    try:
        success = db.update_car_brand(
            brand_id,
            name=brand.get("name"),
            country=brand.get("country"),
        )
        if not success:
            raise HTTPException(status_code=404, detail="Бренд не найден или нет изменений")
        return {"status": "ok", "message": f"Бренд id={brand_id} обновлён"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.put("/api/car_models/{model_id}", summary="Обновить модель автомобиля")
async def put_car_model(model_id: int, model: Dict[str, Any]):
    try:
        success = db.update_car_model(
            model_id,
            brand_id=int(model["brand_id"]) if model.get("brand_id") else None,
            name=model.get("name"),
            production_years=model.get("production_years"),
        )
        if not success:
            raise HTTPException(status_code=404, detail="Модель не найдена или нет изменений")
        return {"status": "ok", "message": f"Модель id={model_id} обновлена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.put("/api/part_categories/{category_id}", summary="Обновить категорию запчастей")
async def put_part_category(category_id: int, category: Dict[str, Any]):
    try:
        success = db.update_part_category(
            category_id,
            category_name=category.get("category_name"),
            description=category.get("description"),
        )
        if not success:
            raise HTTPException(status_code=404, detail="Категория не найдена или нет изменений")
        return {"status": "ok", "message": f"Категория id={category_id} обновлена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.put("/api/part_manufacturers/{manufacturer_id}", summary="Обновить производителя запчастей")
async def put_part_manufacturer(manufacturer_id: int, manufacturer: Dict[str, Any]):
    try:
        success = db.update_part_manufacturer(
            manufacturer_id,
            name=manufacturer.get("name"),
            country=manufacturer.get("country"),
            quality_rating=int(manufacturer["quality_rating"]) if manufacturer.get("quality_rating") is not None else None,
        )
        if not success:
            raise HTTPException(status_code=404, detail="Производитель не найден или нет изменений")
        return {"status": "ok", "message": f"Производитель id={manufacturer_id} обновлён"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.put("/api/auto_parts/{part_id}", summary="Обновить запчасть")
async def put_auto_part(part_id: int, part: Dict[str, Any]):
    try:
        success = db.update_auto_part(
            part_id,
            part_number=part.get("part_number"),
            name=part.get("name"),
            description=part.get("description"),
            category_id=int(part["category_id"]) if part.get("category_id") else None,
            manufacturer_id=int(part["manufacturer_id"]) if part.get("manufacturer_id") else None,
            price=float(part["price"]) if part.get("price") is not None else None,
            quantity_in_stock=int(part["quantity_in_stock"]) if part.get("quantity_in_stock") is not None else None,
        )
        if not success:
            raise HTTPException(status_code=404, detail="Запчасть не найдена или нет изменений")
        return {"status": "ok", "message": f"Запчасть id={part_id} обновлена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.put("/api/part_compatibility/{compatibility_id}", summary="Обновить совместимость запчасти")
async def put_part_compatibility(compatibility_id: int, comp: Dict[str, Any]):
    try:
        success = db.update_part_compatibility(
            compatibility_id,
            part_id=int(comp["part_id"]) if comp.get("part_id") else None,
            car_model_id=int(comp["car_model_id"]) if comp.get("car_model_id") else None,
            compatibility_notes=comp.get("compatibility_notes"),
            installation_complexity=int(comp["installation_complexity"]) if comp.get("installation_complexity") is not None else None,
        )
        if not success:
            raise HTTPException(status_code=404, detail="Запись не найдена или нет изменений")
        return {"status": "ok", "message": f"Совместимость id={compatibility_id} обновлена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.delete("/api/car_brands/{brand_id}", summary="Удалить бренд автомобиля")
async def delete_car_brand(brand_id: int):
    try:
        success = db.delete_car_brand(brand_id)
        if not success:
            raise HTTPException(status_code=404, detail="Бренд не найден")
        return {"status": "ok", "message": f"Бренд id={brand_id} удалён"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.delete("/api/car_models/{model_id}", summary="Удалить модель автомобиля")
async def delete_car_model(model_id: int):
    try:
        success = db.delete_car_model(model_id)
        if not success:
            raise HTTPException(status_code=404, detail="Модель не найдена")
        return {"status": "ok", "message": f"Модель id={model_id} удалена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.delete("/api/part_categories/{category_id}", summary="Удалить категорию запчастей")
async def delete_part_category(category_id: int):
    try:
        success = db.delete_part_category(category_id)
        if not success:
            raise HTTPException(status_code=404, detail="Категория не найдена")
        return {"status": "ok", "message": f"Категория id={category_id} удалена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.delete("/api/part_manufacturers/{manufacturer_id}", summary="Удалить производителя запчастей")
async def delete_part_manufacturer(manufacturer_id: int):
    try:
        success = db.delete_part_manufacturer(manufacturer_id)
        if not success:
            raise HTTPException(status_code=404, detail="Производитель не найден")
        return {"status": "ok", "message": f"Производитель id={manufacturer_id} удалён"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.delete("/api/auto_parts/{part_id}", summary="Удалить запчасть")
async def delete_auto_part(part_id: int):
    try:
        success = db.delete_auto_part(part_id)
        if not success:
            raise HTTPException(status_code=404, detail="Запчасть не найдена")
        return {"status": "ok", "message": f"Запчасть id={part_id} удалена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@app.delete("/api/part_compatibility/{compatibility_id}", summary="Удалить совместимость запчасти")
async def delete_part_compatibility(compatibility_id: int):
    try:
        success = db.delete_part_compatibility(compatibility_id)
        if not success:
            raise HTTPException(status_code=404, detail="Запись не найдена")
        return {"status": "ok", "message": f"Совместимость id={compatibility_id} удалена"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


def start_server():
  uvicorn.run(app, host="127.0.0.1", port=8000, log_level="error")


if __name__ == "__main__":
    import uvicorn
    
    # Создаем необходимые директории если их нет
    os.makedirs("templates", exist_ok=True)
    os.makedirs("static", exist_ok=True)
    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()

    print("=" * 50)
    print("Auto Parts Comparison API v2.0 с пользовательским интерфейсом")
    print(f"Время запуска: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 50)
    print("\nДоступные URL:")
    print("  http://localhost:8000/ - Пользовательский интерфейс")
    print("  http://localhost:8000/docs - Документация API")
    print("  http://localhost:8000/models - Все модели автомобилей")
    print("  http://localhost:8000/health - Проверка состояния")
    print("=" * 50)
    


    webview.create_window('Flask App', "http://127.0.0.1:8000")
    webview.start()