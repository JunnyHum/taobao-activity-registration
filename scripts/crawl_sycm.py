#!/usr/bin/env python3
"""
生意参谋数据爬虫
通过 Cookie 登录态抓取真实商品数据

使用方式：
1. 在浏览器登录淘宝卖家中心
2. 复制 Request Headers 中的 Cookie
3. 运行脚本粘贴 Cookie
"""

import json
import time
import math
import random
from pathlib import Path


def build_session(cookie_string):
    """
    通过 Cookie 构建登录会话
    cookie_string: 浏览器开发者工具复制的完整 Cookie 字符串
    """
    import requests
    session = requests.Session()
    
    # 解析 Cookie 字符串
    cookie_dict = {}
    for part in cookie_string.split(';'):
        part = part.strip()
        if '=' in part:
            key, value = part.split('=', 1)
            cookie_dict[key.strip()] = value.strip()
    
    # 设置 Cookie
    session.cookies.update(cookie_dict)
    
    # 常用请求头（模拟浏览器）
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://sycm.taobao.com/",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    
    return session


def fetch_item_list(session, page=1, page_size=100):
    """
    获取商品列表（生意参谋 → 商品榜单）
    页面：https://sycm.taobao.com/pet/mc/market/index#/market/monitor/item?step=oversea
    
    API 端点示例：
    POST https://sycm.taobao.com/mc/mq/getItemListForTab.json
    """
    url = "https://sycm.taobao.com/mc/mq/getItemListForTab.json"
    
    params = {
        "dateType": "recent7",
        "dateRange": "",
        "device": "0",
        "page": str(page),
        "pageSize": str(page_size),
        "taskParam": "",
        "seller": "true",
        "_": str(int(time.time() * 1000)),
    }
    
    # POST body（根据生意参谋实际接口调整）
    payload = {
        "categoryId": "",
        "property": "",
        "orderType": "1",  # 按加购排序
        "visitStatus": "0",
    }
    
    try:
        resp = session.post(url, params=params, json=payload, timeout=15)
        data = resp.json()
        
        if data.get('code') != 0:
            print(f"   ⚠️ API返回错误: {data.get('message', 'Unknown')}")
            return None
        
        content = data.get('data', {})
        items = content.get('data', [])
        total = content.get('total', 0)
        
        return {'items': items, 'total': total}
        
    except Exception as e:
        print(f"   ❌ 请求失败: {e}")
        return None


def parse_item_fields(raw_item):
    """
    解析生意参谋商品数据字段
    转换为标准化格式：
    - item_id: 商品ID
    - code: 商品编码（如果有）
    - category: 类目
    - sales_7day: 7天销量
    - visitors_7day: 7天访客数
    - stock: 库存
    - add_cart: 加购人数
    """
    # 生意参谋字段映射（根据实际接口响应调整）
    return {
        "item_id": str(raw_item.get('itemId', '')),
        "code": str(raw_item.get('spuId', ''))[:20],  # 编码字段
        "title": raw_item.get('title', ''),
        "category": raw_item.get('categoryName', ''),
        "sales_7day": raw_item.get('soldQuantity', 0) or 0,
        "visitors_7day": raw_item.get('uv', 0) or 0,
        "stock": raw_item.get('stockQuantity', 0) or 0,
        "add_cart": raw_item.get('cartHits', 0) or 0,
    }


def crawl_sycm(cookie_string, max_items=100, delay=2):
    """
    主爬取函数
    
    Args:
        cookie_string: 淘宝 Cookie 字符串
        max_items: 最大抓取数量
        delay: 请求间隔（秒）
    
    Returns:
        list: 商品数据列表
    """
    print("=" * 60)
    print("🏪 生意参谋数据爬虫")
    print("=" * 60)
    
    # 1. 构建会话
    print("\n1. 建立登录会话...")
    session = build_session(cookie_string)
    
    # 2. 验证 Cookie 有效性
    print("2. 验证登录状态...")
    try:
        test_url = "https://sycm.taobao.com/mc/mq/getItemListForTab.json"
        resp = session.get(test_url, timeout=10)
        if resp.status_code == 200:
            print("   ✅ 登录态验证通过")
        else:
            print(f"   ⚠️ 响应状态: {resp.status_code}")
    except Exception as e:
        print(f"   ⚠️ 验证请求失败: {e}")
    
    # 3. 抓取数据
    print(f"\n3. 开始抓取商品数据（最多 {max_items} 条）...")
    all_items = []
    page = 1
    page_size = 50
    
    while len(all_items) < max_items:
        remaining = max_items - len(all_items)
        current_page_size = min(page_size, remaining)
        
        print(f"   抓取第 {page} 页 ({current_page_size} 条)...", end="")
        
        result = fetch_item_list(session, page=page, page_size=current_page_size)
        
        if result is None or not result.get('items'):
            print(" 无数据或请求失败")
            break
        
        for raw_item in result['items']:
            parsed = parse_item_fields(raw_item)
            all_items.append(parsed)
            
            if len(all_items) >= max_items:
                break
        
        total = result.get('total', 0)
        print(f" 获取到 {len(result['items'])} 条 (累计 {len(all_items)}/{total})")
        
        if len(result['items']) < current_page_size:
            break  # 最后一页
        
        page += 1
        time.sleep(delay + random.uniform(0, 1))  # 防风控延迟
    
    print(f"\n✅ 抓取完成：共 {len(all_items)} 条商品数据")
    return all_items


# ============================================================
# 交互式入口
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("🏪 生意参谋数据爬虫 - 交互模式")
    print("=" * 60)
    print()
    print("请在浏览器中完成以下操作：")
    print("1. 登录淘宝卖家中心（https://mai.taobao.com）")
    print("2. 进入 生意参谋 → 商品榜单")
    print("3. 按 F12 打开开发者工具 → Network")
    print("4. 刷新页面，找到任意一个 JSON 请求")
    print("5. 在 Request Headers 中复制 'Cookie:' 后面的全部内容")
    print()
    print("粘贴 Cookie（直接回车结束输入）：")
    print("-" * 60)
    
    lines = []
    while True:
        try:
            line = input()
            if line.strip() == "":
                break
            lines.append(line)
        except EOFError:
            break
    
    cookie_string = "\n".join(lines).strip()
    
    if not cookie_string:
        print("❌ Cookie 不能为空")
        exit(1)
    
    # 转换换行符（有些复制方式会带换行）
    cookie_string = cookie_string.replace("\n", " ").replace("\r", "")
    
    print("-" * 60)
    print(f"Cookie 长度: {len(cookie_string)} 字符")
    print()
    
    # 执行爬取
    items = crawl_sycm(cookie_string, max_items=100)
    
    if items:
        # 保存结果
        output_path = Path(__file__).parent.parent / "output" / "sycm_raw.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 数据已保存: {output_path}")
        print(f"   共 {len(items)} 条记录")
