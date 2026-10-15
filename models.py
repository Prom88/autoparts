from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class PartBase(BaseModel):
    part_number: str
    part_name: str
    description: Optional[str] = None
    category: str
    manufacturer: str
    price: float
    quantity_in_stock: int
    compatibility_notes: Optional[str] = None
    installation_complexity: Optional[int] = None
    stock_status: Optional[str] = None
    price_category: Optional[str] = None

class CarPartsResponse(BaseModel):
    car_brand: str
    car_model: str
    production_years: Optional[str] = None
    parts: List[PartBase]
    total_parts: int
    parts_in_stock: int
    total_price_range: str
    categories_count: int

class CarModelInfo(BaseModel):
    brand: str
    model: str
    production_years: Optional[str] = None
    available_parts_count: int
    avg_part_price: Optional[float] = None
    min_part_price: Optional[float] = None
    max_part_price: Optional[float] = None

class CarModelsResponse(BaseModel):
    models: List[CarModelInfo]

class CategoryInfo(BaseModel):
    category_name: str
    parts_count: int
    min_price: float
    max_price: float
    avg_price: float
    total_in_stock: int
    price_range: Optional[str] = None

class CarCategoriesResponse(BaseModel):
    car_model: str
    categories: List[CategoryInfo]

class SearchRequest(BaseModel):
    car_model: str
    search_term: str

class PriceComparisonItem(BaseModel):
    car_brand: str
    car_model: str
    part_name: str
    category: str
    manufacturer: str
    price: float
    quantity_in_stock: int
    percent_of_avg: Optional[float] = None

class PriceComparisonResponse(BaseModel):
    part_type: str
    items: List[PriceComparisonItem]
    average_price: Optional[float] = None

class CarStatistics(BaseModel):
    total_parts: int
    categories_count: int
    total_in_stock: int
    avg_price: float
    min_price: float
    max_price: float
    total_stock_value: float

class ManufacturerInfo(BaseModel):
    manufacturer: str
    country: str
    quality_rating: Optional[int] = None
    parts_count: int
    avg_price: float

class BodyPartInfo(BaseModel):
    part_number: str
    part_name: str
    description: Optional[str] = None
    manufacturer: str
    price: float
    quantity_in_stock: int
    compatibility_notes: Optional[str] = None
    installation_complexity: Optional[int] = None
    body_part_type: str

class ConsumableInfo(BaseModel):
    part_number: str
    part_name: str
    category: str
    manufacturer: str
    price: float
    quantity_in_stock: int
    compatibility_notes: Optional[str] = None
    replacement_interval: str

class ErrorResponse(BaseModel):
    error: str
    details: Optional[str] = None