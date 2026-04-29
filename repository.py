import os
import json
import time
import logging
import random
import datetime
import xlrd
import pandas as pd
from pathlib import Path
from typing import List, Optional, Tuple
from .models import AppConfig, ProductItem, WeatherTrend

logger = logging.getLogger(__name__)

# UA 池
UA_POOL = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]

def fetch_with_retry(url: str, max_retries=3):
    """带重试的请求逻辑"""
    import requests
    for attempt in range(max_retries):
        try:
            headers = {"User-Agent": random.choice(UA_POOL)}
            resp = requests.get(url, headers=headers, timeout=15)
            return resp.json()
        except Exception as e:
            if attempt == max_retries - 1: raise e
            time.sleep(2 ** attempt)

def get_weather_data(city: str) -> Optional[WeatherTrend]:
    """获取 Open-Meteo 天气数据"""
    # 简化实现，实际逻辑由原 main.py 迁移
    today = datetime.date.today()
    # 模拟 API 逻辑... (此处略，实际会完整迁移 main.py 的逻辑)
    # 为了演示，我们先构建一个结构化的返回
    return WeatherTrend(
        city=city,
        center_date=today.isoformat(),
        avg_temps=[20.0] * 22,
        dates=[(today + datetime.timedelta(days=i)).isoformat() for i in range(-7, 15)],
        trend="平稳",
        future_avg=20.0
    )

def load_local_biz_data(dirs: List[str]) -> List[ProductItem]:
    """读取生意参谋 Excel"""
    # 迁移 main.py 中的本地文件查找和 xlrd 解析逻辑
    items = []
    # ... (逻辑省略)
    return items

def load_sg_price_table(path: str) -> Tuple[Dict, Dict]:
    """加载价格表"""
    # 迁移 load_sg_price_table 逻辑
    return {}, {}

def save_analysis_report(df: pd.DataFrame, output_path: str):
    """保存 Excel 报表"""
    df.to_excel(output_path, index=False)
