import sqlite3
from typing import List, Dict, Any, Optional

class Database:
    def __init__(self, db_path: str = "auto_parts.db"):
        self.db_path = db_path
    
    def get_connection(self):
        """Получить соединение с базой данных"""
        return sqlite3.connect(self.db_path)
    
    def get_parts_by_car_model(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить все запчасти для указанной модели автомобиля"""
        # Нормализуем название модели
        car_model_normalized = car_model.strip().lower()
        
        # Более гибкий запрос с учетом возможных проблем
        query = """
        WITH matched_car AS (
            SELECT cm.id, cm.name, cm.production_years, cb.name as brand_name
            FROM car_models cm
            LEFT JOIN car_brands cb ON cm.brand_id = cb.id
            WHERE LOWER(TRIM(cm.name)) = ? 
            OR cm.name LIKE '%' || ? || '%'
            LIMIT 1
        )
        SELECT 
            ap.id,
            ap.part_number,
            ap.name as part_name,
            ap.description,
            COALESCE(pc.category_name, 'Неизвестно') as category,
            COALESCE(pm.name, 'Неизвестно') as manufacturer,
            ap.price,
            ap.quantity_in_stock,
            mc.brand_name as car_brand,
            mc.name as car_model,
            mc.production_years,
            COALESCE(pcmp.compatibility_notes, 'Нет информации') as compatibility_notes,
            COALESCE(pcmp.installation_complexity, 2) as installation_complexity,
            CASE 
                WHEN ap.quantity_in_stock > 10 THEN 'В наличии'
                WHEN ap.quantity_in_stock > 0 THEN 'Мало'
                ELSE 'Нет в наличии'
            END as stock_status,
            CASE 
                WHEN ap.price < 2000 THEN 'Бюджет'
                WHEN ap.price < 5000 THEN 'Средняя'
                WHEN ap.price < 10000 THEN 'Выше средней'
                ELSE 'Премиум'
            END as price_category
        FROM matched_car mc
        INNER JOIN part_compatibility pcmp ON mc.id = pcmp.car_model_id
        INNER JOIN auto_parts ap ON pcmp.part_id = ap.id
        LEFT JOIN part_categories pc ON ap.category_id = pc.id
        LEFT JOIN part_manufacturers pm ON ap.manufacturer_id = pm.id
        ORDER BY 
            CASE COALESCE(pc.category_name, '')
                WHEN 'Моторные масла' THEN 1
                WHEN 'Фильтры' THEN 2
                WHEN 'Свечи зажигания' THEN 3
                WHEN 'Тормозная система' THEN 4
                WHEN 'Подвеска' THEN 5
                WHEN 'Электрика' THEN 6
                WHEN 'Кузовные детали' THEN 7
                ELSE 8
            END,
            ap.price
        """
        
        try:
            with self.get_connection() as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                # Логируем запрос для отладки
                print(f"DEBUG: Поиск модели: '{car_model}', нормализовано: '{car_model_normalized}'")
                
                cursor.execute(query, (car_model_normalized, car_model_normalized))
                results = cursor.fetchall()
                
                print(f"DEBUG: Найдено записей: {len(results)}")
                
                if results:
                    # Логируем первую запись для отладки
                    first_row = dict(results[0])
                    print(f"DEBUG: Первая запись: {first_row.get('car_brand')} {first_row.get('car_model')}")
                
                return [dict(row) for row in results]
                
        except sqlite3.Error as e:
            print(f"Database error in get_parts_by_car_model: {e}")
            print(f"Query: {query}")
            print(f"Parameters: {car_model_normalized}")
            raise
        except Exception as e:
            print(f"Unexpected error in get_parts_by_car_model: {e}")
            raise
    
    

    
    def get_available_car_models(self) -> List[Dict[str, Any]]:
        """Получить список всех доступных моделей автомобилей с количеством запчастей"""
        query = """
        SELECT 
            cb.name as brand,
            cm.name as model,
            cm.production_years,
            COUNT(DISTINCT ap.id) as available_parts_count,
            ROUND(AVG(ap.price), 2) as avg_part_price,
            MIN(ap.price) as min_part_price,
            MAX(ap.price) as max_part_price
        FROM car_models cm
        JOIN car_brands cb ON cm.brand_id = cb.id
        LEFT JOIN part_compatibility pcmp ON cm.id = pcmp.car_model_id
        LEFT JOIN auto_parts ap ON pcmp.part_id = ap.id
        GROUP BY cm.id
        HAVING available_parts_count > 0
        ORDER BY cb.name, cm.name
        """
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query)
            results = cursor.fetchall()
            
            return [dict(row) for row in results]
    
    
    
    def search_parts(self, car_model: str, search_term: str) -> List[Dict[str, Any]]:
        """Поиск запчастей по названию или описанию"""
        query = """
        SELECT 
            ap.part_number,
            ap.name as part_name,
            ap.description,
            pc.category_name as category,
            pm.name as manufacturer,
            ap.price,
            ap.quantity_in_stock,
            pcmp.compatibility_notes,
            CASE 
                WHEN ap.quantity_in_stock > 0 THEN 'Есть в наличии'
                ELSE 'Под заказ'
            END as availability
        FROM part_compatibility pcmp
        JOIN auto_parts ap ON pcmp.part_id = ap.id
        JOIN car_models cm ON pcmp.car_model_id = cm.id
        JOIN part_categories pc ON ap.category_id = pc.id
        JOIN part_manufacturers pm ON ap.manufacturer_id = pm.id
        WHERE cm.name = ? AND (
            ap.name LIKE ? OR 
            ap.description LIKE ? OR
            ap.part_number LIKE ? OR
            pc.category_name LIKE ?
        )
        ORDER BY ap.quantity_in_stock DESC, pc.category_name, ap.price
        """
        
        search_pattern = f"%{search_term}%"
        params = (car_model, search_pattern, search_pattern, search_pattern, search_pattern)
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, params)
            results = cursor.fetchall()
            
            return [dict(row) for row in results]
    
    def get_categories_for_car(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить категории запчастей для автомобиля со статистикой"""
        query = """
        SELECT 
            pc.category_name as category_name,
            COUNT(ap.id) as parts_count,
            MIN(ap.price) as min_price,
            MAX(ap.price) as max_price,
            ROUND(AVG(ap.price), 2) as avg_price,
            SUM(ap.quantity_in_stock) as total_in_stock
        FROM part_compatibility pcmp
        JOIN auto_parts ap ON pcmp.part_id = ap.id
        JOIN car_models cm ON pcmp.car_model_id = cm.id
        JOIN part_categories pc ON ap.category_id = pc.id
        WHERE cm.name = ?
        GROUP BY pc.category_name
        HAVING parts_count > 0
        ORDER BY parts_count DESC
        """
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (car_model,))
            results = cursor.fetchall()
            
            return [dict(row) for row in results]
    
    def get_price_comparison(self, part_type: str) -> List[Dict[str, Any]]:
        """Сравнение цен на одинаковые типы запчастей для разных автомобилей"""
        query = """
        SELECT 
            cb.name as car_brand,
            cm.name as car_model,
            ap.name as part_name,
            pc.category_name as category,
            pm.name as manufacturer,
            ap.price,
            ap.quantity_in_stock,
            ROUND(ap.price / (SELECT AVG(price) 
                FROM auto_parts ap2 
                JOIN part_categories pc2 ON ap2.category_id = pc2.id 
                WHERE pc2.category_name = pc.category_name) * 100, 0
            ) as percent_of_avg
        FROM part_compatibility pcmp
        JOIN auto_parts ap ON pcmp.part_id = ap.id
        JOIN car_models cm ON pcmp.car_model_id = cm.id
        JOIN car_brands cb ON cm.brand_id = cb.id
        JOIN part_categories pc ON ap.category_id = pc.id
        JOIN part_manufacturers pm ON ap.manufacturer_id = pm.id
        WHERE ap.name LIKE ? OR pc.category_name = ?
        ORDER BY pc.category_name, ap.price DESC
        """
        
        part_pattern = f"%{part_type}%"
        params = (part_pattern, part_type)
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, params)
            results = cursor.fetchall()
            
            return [dict(row) for row in results]
    
    def get_car_statistics(self, car_model: str) -> Dict[str, Any]:
        """Получить статистику по запчастям для автомобиля"""
        query = """
        SELECT 
            COUNT(DISTINCT ap.id) as total_parts,
            COUNT(DISTINCT pc.category_name) as categories_count,
            SUM(ap.quantity_in_stock) as total_in_stock,
            ROUND(AVG(ap.price), 2) as avg_price,
            MIN(ap.price) as min_price,
            MAX(ap.price) as max_price,
            SUM(ap.price * ap.quantity_in_stock) as total_stock_value
        FROM part_compatibility pcmp
        JOIN auto_parts ap ON pcmp.part_id = ap.id
        JOIN car_models cm ON pcmp.car_model_id = cm.id
        JOIN part_categories pc ON ap.category_id = pc.id
        WHERE cm.name = ?
        """
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (car_model,))
            result = cursor.fetchone()
            
            if result:
                return {
                    'total_parts': result[0] or 0,
                    'categories_count': result[1] or 0,
                    'total_in_stock': result[2] or 0,
                    'avg_price': result[3] or 0,
                    'min_price': result[4] or 0,
                    'max_price': result[5] or 0,
                    'total_stock_value': result[6] or 0
                }
            return {}
    
    def get_manufacturers_for_car(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить производителей запчастей для автомобиля"""
        query = """
        SELECT 
            pm.name as manufacturer,
            pm.country,
            pm.quality_rating,
            COUNT(ap.id) as parts_count,
            ROUND(AVG(ap.price), 2) as avg_price
        FROM part_compatibility pcmp
        JOIN auto_parts ap ON pcmp.part_id = ap.id
        JOIN car_models cm ON pcmp.car_model_id = cm.id
        JOIN part_manufacturers pm ON ap.manufacturer_id = pm.id
        WHERE cm.name = ?
        GROUP BY pm.id
        ORDER BY parts_count DESC
        """
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (car_model,))
            results = cursor.fetchall()
            
            return [dict(row) for row in results]
    
    
    
    
    def get_body_parts(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить только кузовные детали для автомобиля"""
  
        query = """
        SELECT 
            ap.part_number,
            ap.name as part_name,
            ap.description,
            pm.name as manufacturer,
            ap.price,
            ap.quantity_in_stock,
            pcmp.compatibility_notes,
            pcmp.installation_complexity,
            pc.category_name as category
        FROM part_compatibility pcmp
        JOIN auto_parts ap ON pcmp.part_id = ap.id
        JOIN car_models cm ON pcmp.car_model_id = cm.id
        LEFT JOIN part_categories pc ON ap.category_id = pc.id
        LEFT JOIN part_manufacturers pm ON ap.manufacturer_id = pm.id
        WHERE cm.name = ? 
            AND (
                pc.category_name LIKE '%кузов%' 
                OR pc.category_name LIKE '%body%'
                OR ap.name LIKE '%фара%'
                OR ap.name LIKE '%бампер%'
                OR ap.name LIKE '%капот%'
                OR ap.name LIKE '%зеркало%'
                OR ap.name LIKE '%дверь%'
                OR ap.name LIKE '%крыло%'
                OR ap.name LIKE '%стекло%'
                OR ap.name LIKE '%крыша%'
                OR ap.name LIKE '%порог%'
            )
        ORDER BY 
            CASE 
                WHEN ap.name LIKE '%фара%' THEN 1
                WHEN ap.name LIKE '%бампер%' THEN 2
                WHEN ap.name LIKE '%капот%' THEN 3
                WHEN ap.name LIKE '%зеркало%' THEN 4
                WHEN ap.name LIKE '%дверь%' THEN 5
                WHEN ap.name LIKE '%крыло%' THEN 6
                ELSE 7
            END,
            ap.price
        """
        
        try:
            with self.get_connection() as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(query, (car_model,))
                results = cursor.fetchall()
                
                print(f"DEBUG: Found {len(results)} body parts for {car_model}")  # Отладка
                
                # Также проверим, какие категории вообще есть
                cursor.execute("""
                    SELECT DISTINCT pc.category_name 
                    FROM part_categories pc 
                    WHERE pc.category_name LIKE '%кузов%'
                """)
                body_categories = cursor.fetchall()
                print(f"DEBUG: Body categories in DB: {[cat[0] for cat in body_categories]}")
                
                return [dict(row) for row in results]
                
        except Exception as e:
            print(f"ERROR in get_body_parts: {e}")
            raise
    
    def get_consumables(self, car_model: str) -> List[Dict[str, Any]]:
        """Получить расходники для ТО автомобиля (категория 'Детали для ТО')"""
        query = """
        SELECT 
            ap.id,
            ap.part_number,
            ap.name as part_name,
            ap.description,
            pc.category_name as category,
            pm.name as manufacturer,
            ap.price,
            ap.quantity_in_stock,
            cb.name as car_brand,
            cm.name as car_model,
            cm.production_years,
            COALESCE(pcmp.compatibility_notes, 'Стандартная замена при ТО') as compatibility_notes,
            COALESCE(pcmp.installation_complexity, 1) as installation_complexity,
            CASE 
                WHEN ap.name LIKE '%масло%' OR ap.name LIKE '%жидкость%' THEN 'Жидкости'
                WHEN ap.name LIKE '%фильтр%' THEN 'Фильтры'
                WHEN ap.name LIKE '%свеч%' THEN 'Свечи'
                ELSE 'Другие расходники'
            END as consumable_type
        FROM part_compatibility pcmp
        INNER JOIN auto_parts ap ON pcmp.part_id = ap.id
        INNER JOIN car_models cm ON pcmp.car_model_id = cm.id
        INNER JOIN car_brands cb ON cm.brand_id = cb.id
        LEFT JOIN part_categories pc ON ap.category_id = pc.id
        LEFT JOIN part_manufacturers pm ON ap.manufacturer_id = pm.id
        WHERE cm.name = ? AND pc.category_name = 'Детали для ТО'
        ORDER BY 
            CASE 
                WHEN ap.name LIKE '%масло%' OR ap.name LIKE '%жидкость%' THEN 1
                WHEN ap.name LIKE '%фильтр%' THEN 2
                WHEN ap.name LIKE '%свеч%' THEN 3
                ELSE 4
            END,
            ap.price
        """
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (car_model,))
            results = cursor.fetchall()
            
            return [dict(row) for row in results]
    
            
    def get_cars_with_most_expensive_parts(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Получить автомобили с самыми дорогими запчастями"""
        query = """
        SELECT 
            cb.name as brand,
            cm.name as model,
            cm.production_years,
            COUNT(DISTINCT ap.id) as parts_count,
            ROUND(AVG(ap.price), 2) as avg_price,
            MAX(ap.price) as max_price,
            MIN(ap.price) as min_price,
            SUM(ap.price * ap.quantity_in_stock) as total_stock_value
        FROM car_models cm
        JOIN car_brands cb ON cm.brand_id = cb.id
        JOIN part_compatibility pcmp ON cm.id = pcmp.car_model_id
        JOIN auto_parts ap ON pcmp.part_id = ap.id
        WHERE ap.price IS NOT NULL
        GROUP BY cm.id
        HAVING parts_count > 0
        ORDER BY max_price DESC, avg_price DESC
        LIMIT ?
        """
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (limit,))
            results = cursor.fetchall()
            
            return [dict(row) for row in results]

    def get_cars_with_cheapest_parts(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Получить автомобили с самыми дешевыми запчастями"""
        query = """
        SELECT 
            cb.name as brand,
            cm.name as model,
            cm.production_years,
            COUNT(DISTINCT ap.id) as parts_count,
            ROUND(AVG(ap.price), 2) as avg_price,
            MAX(ap.price) as max_price,
            MIN(ap.price) as min_price,
            SUM(ap.price * ap.quantity_in_stock) as total_stock_value
        FROM car_models cm
        JOIN car_brands cb ON cm.brand_id = cb.id
        JOIN part_compatibility pcmp ON cm.id = pcmp.car_model_id
        JOIN auto_parts ap ON pcmp.part_id = ap.id
        WHERE ap.price IS NOT NULL AND ap.quantity_in_stock > 0
        GROUP BY cm.id
        HAVING parts_count > 0
        ORDER BY min_price ASC, avg_price ASC
        LIMIT ?
        """
        
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (limit,))
            results = cursor.fetchall()
            
            return [dict(row) for row in results]