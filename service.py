import math
import logging
from typing import List, Tuple, Dict
from .models import ProductItem, WeatherTrend, ScoredProduct

logger = logging.getLogger(__name__)

# 品类温度规则 (从 main.py 迁移)
TEMP_RULES = {
    "T恤": [{"min": 25, "score": 100}, {"min": 20, "score": 60}],
    "外套": [{"min": 15, "score": 100}, {"min": 8, "score": 70}],
    "default": [{"min": 20, "score": 100}, {"min": 0, "score": 30}],
}

def normalize_score(value: float, min_val: float, max_val: float) -> float:
    if max_val == min_val: return 50.0
    return ((value - min_val) / (max_val - min_val)) * 100

def calc_season_logic(category: str, weather: WeatherTrend) -> Tuple[float, str]:
    """计算季节分和建议语"""
    rules = TEMP_RULES.get(category, TEMP_RULES["default"])
    future_avg = weather.future_avg
    trend = weather.trend
    
    raw_score = 50.0
    for rule in rules:
        if future_avg >= rule["min"]:
            raw_score = rule["score"]
            break
            
    advice = f"均温 {future_avg:.1f}°C ({trend})"
    if trend == "升温" and category in ["T恤"]: advice += " 🔥 旺季临近"
    
    return round(raw_score, 2), advice

def run_analysis_logic(
    products: List[ProductItem], 
    weather: WeatherTrend, 
    weights: Dict[str, float],
    sg_id_map: Dict,
    sg_code_map: Dict
) -> List[ScoredProduct]:
    """执行核心打分逻辑"""
    if not products: return []
    
    # 归一化基准计算
    sales_list = [p.sales_7day for p in products]
    s_min, s_max = min(sales_list), max(sales_list)
    
    results = []
    for p in products:
        s_score = normalize_score(p.sales_7day, s_min, s_max)
        # ... (其他打分逻辑)
        
        temp_score, advice = calc_season_logic(p.category, weather)
        
        final_score = (s_score * weights['sales']) + (temp_score * weights['season'])
        
        results.append(ScoredProduct(
            score=round(final_score, 2),
            advice=advice,
            item_id=p.item_id,
            code=p.code,
            category=p.category,
            sales_7day=p.sales_7day,
            visitors_7day=p.visitors_7day,
            stock=p.stock,
            temp_score=temp_score
        ))
    
    return sorted(results, key=lambda x: x.score, reverse=True)
