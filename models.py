from pydantic import BaseModel, Field
from typing import List, Optional, Dict

class ConfigPaths(BaseModel):
    biz_data_dirs: List[str]
    sg_price_table: str
    archive_dir: str

class SettingsWeights(BaseModel):
    sales: float
    visitors: float
    stock: float
    season: float

class AppConfig(BaseModel):
    paths: ConfigPaths
    settings: Dict
    auth: Dict

class WeatherTrend(BaseModel):
    city: str
    center_date: str
    avg_temps: List[float]
    dates: List[str]
    trend: str
    future_avg: float

class ProductItem(BaseModel):
    item_id: str
    code: str
    category: str
    sales_7day: int
    visitors_7day: int
    stock: int
    add_cart: int

class ScoredProduct(BaseModel):
    score: float
    advice: str
    item_id: str
    code: str
    category: str
    sales_7day: int
    visitors_7day: int
    stock: int
    final_price: Optional[float] = None
    activity_price: Optional[float] = None
    discount_amount: Optional[float] = None
    temp_score: float
    is_range: bool = False
    price_range_raw: Optional[str] = None
