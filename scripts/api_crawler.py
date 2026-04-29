#!/usr/bin/env python3
"""
生意参谋 API 爬虫
通过 Cookie 直接调用 API，无需浏览器
"""

import json
import time
import math
import random
import re
from pathlib import Path
from datetime import datetime

import requests


CHROMEDRIVER_PATH = "/opt/homebrew/bin/chromedriver"
COOKIE_FILE = Path(__file__).parent.parent / "cookies" / "taobao_cookies.json"
OUTPUT_DIR = Path(__file__).parent.parent / "output"


def build_session():
    """构建带 Cookie 的请求 Session"""
    session = requests.Session()
    
    # 加载 Cookie
    if COOKIE_FILE.exists():
        cookies = json.load(open(COOKIE_FILE, 'r', encoding='utf-8'))
        for c in cookies:
            session.cookies.set(c['name'], c['value'], domain=c.get('domain', '.taobao.com'))
    
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://sycm.taobao.com/mc/market/index",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    return session


def parse_number(text):
    """从文本提取数字"""
    if not text:
        return 0
    text = text.replace(',', '').replace('%', '')
    match = re.search(r'[\d.]+', str(text))
    return int(float(match.group())) if match else 0


def crawl_by_api():
    """
    通过 API 抓取商品数据
    
    生意参谋商品榜单 API：
    POST https://sycm.taobao.com/mc/mq/getItemListForTab.json
    """
    print("=" * 60)
    print("🏪 生意参谋 API 爬虫")
    print("=" * 60)
    
    session = build_session()
    
    all_items = []
    page = 1
    page_size = 50
    
    print(f"\n开始抓取（每页 {page_size} 条）...")
    
    while len(all_items) < 100:
        url = "https://sycm.taobao.com/mc/mq/getItemListForTab.json"
        
        params = {
            "dateType": "recent7",      # 近7天
            "dateRange": "",
            "device": "0",
            "page": str(page),
            "pageSize": str(page_size),
            "taskParam": "",
            "seller": "true",
            "_": str(int(time.time() * 1000)),
        }
        
        payload = {
            "categoryId": "",
            "property": "",
            "orderType": "1",  # 按加购排序
            "visitStatus": "0",
        }
        
        print(f"  第 {page} 页...", end=" ")
        
        try:
            resp = session.post(url, params=params, json=payload, timeout=15)
            data = resp.json()
            
            if data.get('code') != 0:
                print(f"API错误: {data.get('message', 'Unknown')}")
                break
            
            content = data.get('data', {})
            items = content.get('data', [])
            total = content.get('total', 0)
            
            if not items:
                print("无数据")
                break
            
            for raw in items:
                # 提取字段
                item_id = str(raw.get('itemId', ''))
                title = raw.get('title', '')
                category = raw.get('categoryName', '')
                sales_7day = parse_number(raw.get('soldQuantity', 0))
                visitors_7day = parse_number(raw.get('uv', 0))
                stock = parse_number(raw.get('stockQuantity', 0))
                add_cart = parse_number(raw.get('cartHits', 0))
                
                all_items.append({
                    'item_id': item_id,
                    'title': title[:80],
                    'category': category,
                    'sales_7day': sales_7day,
                    'visitors_7day': visitors_7day,
                    'stock': stock,
                    'add_cart': add_cart,
                })
                
                if len(all_items) >= 100:
                    break
            
            print(f"获取 {len(items)} 条 (累计 {len(all_items)}/{total})")
            
            if len(items) < page_size:
                break  # 最后一页
                
            page += 1
            time.sleep(1 + random.uniform(0, 0.5))  # 防风控延迟
            
        except Exception as e:
            print(f"请求失败: {e}")
            break
    
    return all_items


if __name__ == "__main__":
    items = crawl_by_api()
    
    if items:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        json_file = OUTPUT_DIR / f"sycm_api_items_{ts}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        print(f"\n✅ 保存: {json_file}")
        print(f"   共 {len(items)} 条")
    else:
        print("\n⚠️ 未获取到数据")
        print("可能原因：")
        print("  1. Cookie 已过期")
        print("  2. 没有生意参谋权限")
        print("  3. API 地址不正确")
