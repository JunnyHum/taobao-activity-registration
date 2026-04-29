#!/usr/bin/env python3
"""
淘宝C店活动报名工具（超级88选品）
功能：从生意参谋抓取商品数据，计算综合评分，输出Excel
"""

import os
import sys
import json
import time
import math
import random
import logging
import datetime
import urllib.request
import pandas as pd
import openpyxl
from pathlib import Path

# ============================================================
# 日志与配置
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

CONFIG_FILE = Path(__file__).parent / "config.json"
WEATHER_CACHE_FILE = Path(__file__).parent / "weather_cache.json"

DEFAULT_CONFIG = {
    "paths": {
        "biz_data_dirs": [
            "~/Desktop/活动报名8折商品/",
            "~/Desktop/淘宝店铺/生意参谋数据/"
        ],
        "sg_price_table": "~/Desktop/淘宝店铺/店铺商品表/SG网红店商品表.xlsx",
        "archive_dir": "~/Desktop/淘宝店铺/归档/"
    },
    "settings": {
        "city": "上海",
        "weights": {
            "sales": 0.45,
            "visitors": 0.35,
            "stock": 0.20,
            "season": 0.15
        }
    },
    "auth": {
        "username": "",
        "session_cookie": "",
        "last_run": None
    }
}

def load_config():
    """加载配置文件，支持路径展开"""
    if not CONFIG_FILE.exists():
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, ensure_ascii=False, indent=2)
        logger.info(f"已生成默认配置: {CONFIG_FILE}")

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        config = json.load(f)
    
    # 路径处理
    paths = config.get("paths", {})
    if "biz_data_dirs" in paths:
        paths["biz_data_dirs"] = [os.path.expanduser(p) for p in paths["biz_data_dirs"]]
    if "sg_price_table" in paths:
        paths["sg_price_table"] = os.path.expanduser(paths["sg_price_table"])
    if "archive_dir" in paths:
        paths["archive_dir"] = os.path.expanduser(paths["archive_dir"])
    
    return config

def save_config(config):
    """保存配置文件"""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

# ============================================================
# 反爬策略配置
# ============================================================

# UA池（随机切换User-Agent）
UA_POOL = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1",
]

def get_random_ua():
    """随机获取UA"""
    return random.choice(UA_POOL)

def random_delay(min_sec=1, max_sec=3):
    """随机延迟（模拟人工操作）"""
    delay = random.uniform(min_sec, max_sec)
    time.sleep(delay)

def build_request_headers(extra=None):
    """构建请求头（带随机UA）"""
    headers = {
        "User-Agent": get_random_ua(),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Cache-Control": "no-cache",
    }
    if extra:
        headers.update(extra)
    return headers

def fetch_with_retry(url, max_retries=3, initial_delay=1):
    """带指数退避的请求（防风控）"""
    import requests as req_lib
    delay = initial_delay
    for attempt in range(max_retries):
        try:
            resp = req_lib.get(url, headers=build_request_headers(), timeout=15)
            return resp.json()
        except (req_lib.RequestException, json.JSONDecodeError) as e:
            if attempt < max_retries - 1:
                logger.warning(f"请求失败(尝试{attempt+1}/{max_retries}): {e}")
                time.sleep(delay)
                delay *= 2
                delay += random.uniform(0, 1)
            else:
                logger.error(f"请求最终失败: {e}")
                raise e
    return None

# 温度品类匹配规则（均温区间 → 品类得分）
TEMP_RULES = {
    "T恤": [
        {"min": 25, "score": 100},
        {"min": 20, "score": 60},
        {"min": 15, "score": 30},
        {"min": 0, "score": 10},
    ],
    "长袖": [
        {"min": 28, "score": 70},
        {"min": 22, "score": 100},
        {"min": 16, "score": 80},
        {"min": 10, "score": 40},
        {"min": 0, "score": 20},
    ],
    "运动裤": [
        {"min": 25, "score": 80},
        {"min": 18, "score": 100},
        {"min": 10, "score": 60},
        {"min": 0, "score": 30},
    ],
    "外套": [
        {"min": 22, "score": 60},
        {"min": 15, "score": 100},
        {"min": 8, "score": 70},
        {"min": 0, "score": 40},
    ],
    "default": [
        {"min": 20, "score": 100},
        {"min": 10, "score": 60},
        {"min": 0, "score": 30},
    ],
}


def normalize_score(value, min_val, max_val):
    """将值归一化到 0-100"""
    if max_val == min_val:
        return 50.0
    return ((value - min_val) / (max_val - min_val)) * 100

def get_temperature_data(lat=31.23, lon=121.49, city="上海"):
    """获取前后15天天气（今天为基准，共31天）"""
    today = datetime.date.today()
    past_start = (today - datetime.timedelta(days=7)).isoformat()
    past_end = (today - datetime.timedelta(days=1)).isoformat()
    future_start = today.isoformat()
    future_end = (today + datetime.timedelta(days=15)).isoformat()

    # 检查缓存（1小时内有效）
    if WEATHER_CACHE_FILE.exists():
        try:
            with open(WEATHER_CACHE_FILE, "r", encoding="utf-8") as f:
                cache = json.load(f)
            cache_time = cache.get("fetch_time", 0)
            if time.time() - cache_time < 3600 and cache["data"].get("center_date") == today.isoformat():
                return cache["data"]
        except (json.JSONDecodeError, IOError):
            pass

    all_dates, all_max, all_min, all_avg = [], [], [], []

    # 1. 历史7天（Open-Meteo Archive API）
    try:
        archive_url = (f"https://archive-api.open-meteo.com/v1/archive"
                       f"?latitude={lat}&longitude={lon}"
                       f"&start_date={past_start}&end_date={past_end}"
                       f"&daily=temperature_2m_max,temperature_2m_min"
                       f"&timezone=Asia%2FShanghai")
        random_delay(0.5, 1.5)
        archive = fetch_with_retry(archive_url)
        if archive:
            archive_daily = archive.get("daily", {})
            for i in range(len(archive_daily.get("time", []))):
                t_max = archive_daily["temperature_2m_max"][i]
                t_min = archive_daily["temperature_2m_min"][i]
                all_dates.append(archive_daily["time"][i])
                all_max.append(t_max)
                all_min.append(t_min)
                all_avg.append(round((t_max + t_min) / 2, 1))
    except Exception as e:
        logger.error(f"历史天气获取失败: {e}")

    # 2. 今天 + 未来15天（Open-Meteo Forecast API）
    try:
        forecast_url = (f"https://api.open-meteo.com/v1/forecast"
                        f"?latitude={lat}&longitude={lon}"
                        f"&daily=temperature_2m_max,temperature_2m_min"
                        f"&timezone=Asia%2FShanghai&forecast_days=16")
        random_delay(0.5, 1.5)
        forecast = fetch_with_retry(forecast_url)
        if forecast:
            forecast_daily = forecast.get("daily", {})
            for i in range(len(forecast_daily.get("time", []))):
                t_max = forecast_daily["temperature_2m_max"][i]
                t_min = forecast_daily["temperature_2m_min"][i]
                all_dates.append(forecast_daily["time"][i])
                all_max.append(t_max)
                all_min.append(t_min)
                all_avg.append(round((t_max + t_min) / 2, 1))
    except Exception as e:
        logger.error(f"预报天气获取失败: {e}")

    if not all_dates:
        return None

    weather_data = {
        "city": city,
        "center_date": today.isoformat(),
        "dates": all_dates,
        "temp_max": all_max,
        "temp_min": all_min,
        "avg_temps": all_avg,
        "past_days": 7,
        "future_days": 15,
    }

    # 缓存
    try:
        cache = {"fetch_time": time.time(), "data": weather_data}
        with open(WEATHER_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except IOError as e:
        logger.warning(f"无法保存天气缓存: {e}")

    return weather_data

def calc_temp_score(category, weather_data):
    """计算品类温度匹配分（0-100）— 增加趋势与季节判定"""
    if weather_data is None:
        return 50, "—", "天气数据缺失"

    avg_temps = weather_data["avg_temps"]
    dates = weather_data["dates"]
    center_date = weather_data.get("center_date")
    
    try:
        today_idx = dates.index(center_date)
    except (ValueError, KeyError):
        today_idx = len(avg_temps) // 2

    # 趋势分析：比较未来7天与过去7天
    past_week = avg_temps[max(0, today_idx-7):today_idx]
    future_week = avg_temps[today_idx:min(len(avg_temps), today_idx+7)]
    
    past_avg = sum(past_week) / len(past_week) if past_week else avg_temps[today_idx]
    future_avg = sum(future_week) / len(future_week) if future_week else avg_temps[today_idx]
    diff = future_avg - past_avg

    trend = "平稳"
    if diff > 2: trend = "升温"
    elif diff < -2: trend = "降温"

    # 匹配评分
    rules = TEMP_RULES.get(category, TEMP_RULES["default"])
    raw_score = 50
    for rule in rules:
        if future_avg >= rule["min"]:
            raw_score = rule["score"]
            break

    # 季节风险判定
    tag = "➖ 正常"
    advice = f"均温 {future_avg:.1f}°C ({trend})"
    
    if trend == "升温":
        if category in ["T恤", "短裤"]: 
            tag = "🔥 旺季临近"
            advice += "，建议报名"
        elif category in ["羽绒服", "棉服"]: 
            tag = "⚠️ 过季风险"
            advice += "，谨防退货"
    elif trend == "降温":
        if category in ["外套", "卫衣", "毛衣"]: 
            tag = "🔥 需求上升"
            advice += "，建议报名"
        elif category in ["T恤"]: 
            tag = "❄️ 遇冷"
            advice += "，需求减弱"

    # 如果是严重过季，给予分数惩罚
    if (trend == "升温" and future_avg > 25 and category in ["棉服", "羽绒服"]) or \
       (trend == "降温" and future_avg < 10 and category in ["T恤"]):
        raw_score = max(0, raw_score - 30)
        tag = "⛔ 严重过季"
        advice += "，严重不匹配"

    return round(raw_score, 2), tag, advice


def load_local_biz_data(biz_dirs):
    """从本地生意参谋文件读取数据（支持配置多个目录）"""
    import xlrd
    
    biz_path = None
    for d in biz_dirs:
        biz_dir = Path(d)
        if not biz_dir.exists():
            continue
        
        # 尝试子目录
        subdirs = [sd for sd in biz_dir.iterdir() if sd.is_dir()]
        found = False
        for subdir in sorted(subdirs, key=lambda sd: -sd.stat().st_mtime):
            files = sorted(subdir.glob('*生意参谋*.xls'), key=lambda f: -f.stat().st_mtime)
            if files:
                biz_path = files[0]
                found = True
                break
        if found: break

        # 根目录查找
        files = sorted(biz_dir.glob('*生意参谋*.xls'), key=lambda f: -f.stat().st_mtime)
        if not files:
            files = [f for f in biz_dir.glob('*.xls') if '生意参谋' in f.name]
        if files:
            biz_path = files[0]
            break

    if not biz_path:
        return []

    try:
        wb = xlrd.open_workbook(biz_path)
        ws = wb.sheet_by_index(0)
        headers = ws.row_values(4)

        def to_int(v):
            if v in ['', '-', None]: return 0
            try: return int(str(v).replace(',', ''))
            except (ValueError, TypeError): return 0

        items = []
        for row_idx in range(5, ws.nrows):
            row = dict(zip(headers, ws.row_values(row_idx)))
            item_id = str(int(row.get('商品ID', 0))) if row.get('商品ID') else ''
            code = str(row.get('货号', '')).strip()
            if not code: continue
            items.append({
                'item_id': item_id,
                'code': code,
                'category': str(row.get('商品类型', '其他')),
                'sales_7day': to_int(row.get('支付件数')),
                'visitors_7day': to_int(row.get('商品访客数')),
                'stock': 0,
                'add_cart': to_int(row.get('商品加购件数')),
            })
        logger.info(f"使用本地生意参谋数据: {biz_path.name} ({len(items)}条)")
        return items
    except (xlrd.XLRDError, IOError, Exception) as e:
        logger.error(f"本地生意参谋读取失败: {e}")
        return []

def fetch_product_data(config):
    """获取商品数据（根据 config.settings.data_mode 决定优先级）"""
    paths = config.get("paths", {})
    settings = config.get("settings", {})
    mode = settings.get("data_mode", "auto") # auto, local, crawler, mock
    
    # 1. 尝试本地文件 (如果模式允许)
    if mode in ["auto", "local"]:
        local_data = load_local_biz_data(paths.get("biz_data_dirs", []))
        if local_data:
            return local_data
        if mode == "local":
            logger.error("本地模式未找到数据，退出")
            return []

    # 2. 尝试爬虫 (如果模式允许)
    if mode in ["auto", "crawler"]:
        try:
            from scripts.auto_crawler import crawl, save_items
            logger.info("启动生意参谋数据获取...")
            # 如果是 auto 模式，默认无头；如果是 crawler 模式，默认有头以便可能需要的登录
            is_headless = True if mode == "auto" else False
            items = crawl(max_items=100, headless=is_headless)
            if items:
                save_items(items, prefix="sycm")
                return items
        except Exception as e:
            logger.error(f"爬虫执行出错: {e}")
        
        if mode == "crawler":
            logger.error("爬虫模式执行失败，退出")
            return []

    # 3. 模拟数据 (仅在 auto 或 mock 模式下)
    if mode in ["auto", "mock"]:
        logger.warning("进入模拟数据模式")
        sg_path = paths.get("sg_price_table")
        if sg_path and Path(sg_path).exists():
            try:
                import pandas as pd
                import random
                sg_df = pd.read_excel(sg_path, sheet_name='正价').head(100)
                mock_data = []
                for _, row in sg_df.iterrows():
                    mock_data.append({
                        "item_id": str(row['商品ID']),
                        "code": str(row['商品编码']),
                        "category": str(row['类目']),
                        "sales_7day": random.randint(100, 3000),
                        "visitors_7day": random.randint(1000, 15000),
                        "stock": random.randint(500, 10000),
                        "add_cart": random.randint(50, 800),
                    })
                return mock_data
            except Exception as e:
                logger.error(f"模拟数据生成失败: {e}")
    
    return []


def load_sg_price_table(sg_path):
    """加载SG商品价格表，返回 (id_map, code_map)"""
    try:
        import pandas as pd
        xls = pd.ExcelFile(sg_path)
        sg_df = pd.read_excel(xls, sheet_name='正价')
        sg_df['商品ID'] = sg_df['商品ID'].astype(str)
        id_map = {}
        code_map = {}
        for _, row in sg_df.iterrows():
            item_id = str(row['商品ID'])
            code = str(row['商品编码'])
            price_val = row['价格']
            is_range = False
            if isinstance(price_val, str) and '-' in price_val:
                is_range = True
                price = float(price_val.split('-')[0])
            else:
                price = float(price_val)
            cat = str(row.get('类目', '其他')).strip()
            if cat == 'nan': cat = '其他'
            
            item_info = {'code': code, 'price': price, 'category': cat, 'is_range': is_range, 'price_raw': str(price_val)}
            id_map[item_id] = item_info
            if code not in code_map:
                code_map[code] = item_info
        logger.info(f"SG商品表已加载: {len(sg_df)} 条记录")
        return id_map, code_map
    except Exception as e:
        logger.error(f"SG商品表加载失败: {e}")
        return {}, {}

def process_data(raw_data, config, weather_data=None, sg_id_map=None, sg_code_map=None):
    """处理数据，计算评分，匹配价格"""
    if not raw_data:
        return pd.DataFrame(), {}

    weights = config["settings"]["weights"]
    df = pd.DataFrame(raw_data)

    sales_min, sales_max = df["sales_7day"].min(), df["sales_7day"].max()
    visitor_min, visitor_max = df["visitors_7day"].min(), df["visitors_7day"].max()
    stock_min, stock_max = df["stock"].min(), df["stock"].max()

    results = []
    category_stats = {}
    for _, row in df.iterrows():
        sales_score = normalize_score(row["sales_7day"], sales_min, sales_max)
        visitor_score = normalize_score(row["visitors_7day"], visitor_min, visitor_max)
        stock_score = normalize_score(row["stock"], stock_min, stock_max)

        base_score = (
            sales_score * weights["sales"] +
            visitor_score * weights["visitors"] +
            stock_score * weights["stock"]
        )

        item_id = str(row.get('item_id', ''))
        code = str(row.get('code', ''))
        
        cat = '其他'
        if sg_id_map and item_id in sg_id_map:
            cat = sg_id_map[item_id].get('category', '其他')
        elif sg_code_map and code in sg_code_map:
            cat = sg_code_map[code].get('category', '其他')
        
        if cat == '其他':
            cat = str(row.get('category', code if code else '其他'))

        temp_score, season_tag, temp_advice = calc_temp_score(cat, weather_data)
        final_score = round(base_score + temp_score * weights["season"], 2)

        is_range = False
        price_range = None
        if sg_id_map and item_id in sg_id_map:
            is_range = sg_id_map[item_id].get('is_range', False)
            price_range = sg_id_map[item_id].get('price_raw', None)
        elif sg_code_map and code in sg_code_map:
            is_range = sg_code_map[code].get('is_range', False)
            price_range = sg_code_map[code].get('price_raw', None)

        if cat not in category_stats:
            category_stats[cat] = {"count": 0, "avg_score": 0, "season_tag": season_tag, "temp_advice": temp_advice}
        category_stats[cat]["count"] += 1
        category_stats[cat]["avg_score"] = (category_stats[cat]["avg_score"] * (category_stats[cat]["count"] - 1) + final_score) / category_stats[cat]["count"]

        final_price = None
        if sg_id_map and item_id in sg_id_map:
            final_price = sg_id_map[item_id].get('price')
            code = sg_id_map[item_id].get('code', '')
        elif sg_code_map and code in sg_code_map:
            final_price = sg_code_map[code].get('price')

        if final_price is not None:
            activity_price = math.ceil(final_price / 0.8)
            discount_price = activity_price - final_price
        else:
            activity_price, discount_price = None, None

        results.append({
            "综合评分": final_score,
            "季节标签": season_tag,
            "推荐建议": temp_advice,
            "商品ID": item_id,
            "商品编码": code,
            "商品分类": cat,
            "商品链接": f"https://item.taobao.com/item.htm?id={item_id}",
            "7天销量": row["sales_7day"],
            "7天访客数": row["visitors_7day"],
            "加购数": row.get("add_cart", 0),
            "库存数": row["stock"],
            "最终到手价": final_price,
            "活动参与价": activity_price,
            "立减金额": discount_price,
            "温度匹配分": temp_score,
            "销量权重分": round(sales_score * weights["sales"], 2),
            "访客权重分": round(visitor_score * weights["visitors"], 2),
            "库存权重分": round(stock_score * weights["stock"], 2),
            "价格区间": price_range if is_range else None,
            "是否区间价": '是' if is_range else '否',
        })

    result_df = pd.DataFrame(results)
    if not result_df.empty:
        result_df = result_df.sort_values("综合评分", ascending=False).reset_index(drop=True)
    return result_df, category_stats

def print_weather_report(weather_data):
    """打印天气简报"""
    if not weather_data: return
    logger.info(f"城市: {weather_data['city']} | 基准日期: {weather_data['center_date']}")
    avg = sum(weather_data['avg_temps']) / len(weather_data['avg_temps'])
    logger.info(f"未来15天平均气温: {avg:.1f}°C")

def export_to_excel(df, config, filename):
    """导出到Excel"""
    output_dir = Path(__file__).parent / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    local_file = output_dir / filename
    
    df_normal = df[df["是否区间价"] == "否"].drop(columns=["价格区间", "是否区间价"])
    df_range = df[df["是否区间价"] == "是"]
    
    with pd.ExcelWriter(local_file, engine="openpyxl") as writer:
        df_normal.to_excel(writer, sheet_name="推荐商品", index=False)
        if not df_range.empty:
            df_range.to_excel(writer, sheet_name="区间价商品", index=False)
    
    # 尝试复制到归档目录
    archive_dir = Path(config["paths"]["archive_dir"])
    if archive_dir.exists():
        import shutil
        dst = archive_dir / filename
        shutil.copy(local_file, dst)
        return str(dst)
    return str(local_file)

def main():
    logger.info("=" * 40)
    logger.info("🏪 淘宝超级88选品工具 (优化版)")
    logger.info("=" * 40)

    config = load_config()
    
    # 1. 天气
    weather_data = get_temperature_data(city=config["settings"]["city"])
    print_weather_report(weather_data)

    # 2. 价格表
    sg_path = config["paths"]["sg_price_table"]
    sg_id_map, sg_code_map = {}, {}
    if Path(sg_path).exists():
        sg_id_map, sg_code_map = load_sg_price_table(sg_path)
    else:
        logger.warning(f"SG价格表不存在: {sg_path}")

    # 3. 获取数据
    raw_data = fetch_product_data(config)
    if not raw_data:
        logger.error("未获取到商品数据，退出")
        return

    # 4. 处理
    result_df, category_stats = process_data(raw_data, config, weather_data, sg_id_map, sg_code_map)

    # 5. 导出
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"超级88选品_{ts}.xlsx"
    final_path = export_to_excel(result_df, config, filename)
    
    logger.info(f"✅ 处理完成! 结果已保存至: {final_path}")
    
    if sys.stdin.isatty():
        choice = input("\n是否打开结果文件？(y/n): ").strip().lower()
        if choice == 'y':
            os.system(f"open '{final_path}'")

if __name__ == "__main__":
    main()

