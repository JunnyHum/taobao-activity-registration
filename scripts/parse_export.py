#!/usr/bin/env python3
"""
解析生意参谋导出的 XLS 文件，转换为标准化数据格式
"""

import sys
import re
import pandas as pd
from pathlib import Path

sys_path = str(Path(__file__).parent.parent)
sys.path.insert(0, sys_path)


def parse_number(text):
    """解析带逗号的数字"""
    if pd.isna(text):
        return 0
    text = str(text).strip()
    text = text.replace(',', '').replace(' ', '')
    try:
        if '%' in text:
            return float(text.replace('%', '')) / 100
        return int(float(text))
    except:
        return 0


def parse_export(file_path, max_items=100):
    """解析生意参谋导出的 XLS/XLSX 文件"""
    print(f"   读取: {file_path}")
    
    # 读取（跳过前4行标题行）
    if file_path.suffix == '.xls':
        df = pd.read_excel(file_path, engine='xlrd', header=None)
    else:
        df = pd.read_excel(file_path, header=None)
    
    # 找到表头行（统计日期在第0列的那个）
    header_row = None
    for i, row in df.iterrows():
        if str(row.iloc[0]) == '统计日期':
            header_row = i
            break
    
    if header_row is None:
        print("   ⚠️ 无法找到表头行")
        return []
    
    # 设置表头
    df.columns = df.iloc[header_row].values
    df = df.iloc[header_row + 1:].reset_index(drop=True)
    
    # 去重：按商品ID分组取最新一条
    df = df.drop_duplicates(subset=['商品ID'], keep='first')
    
    items = []
    for _, row in df.iterrows():
        if len(items) >= max_items:
            break
        
        item_id = str(row.get('商品ID', '')).strip()
        if not item_id or item_id == 'nan':
            continue
        
        title = str(row.get('商品名称', '')).strip()
        code = str(row.get('货号', '')).strip()
        
        # 访客数
        visitors = parse_number(row.get('商品访客数', 0))
        
        # 加购件数
        add_cart = parse_number(row.get('商品加购件数', 0))
        
        # 支付件数（作为销量）
        sales = parse_number(row.get('支付件数', 0))
        
        # 支付金额
        sales_amount = parse_number(row.get('支付金额', 0))
        
        # 下单件数
        orders = parse_number(row.get('下单件数', 0))
        
        # 竞争力评分
        score = str(row.get('竞争力评分', '-')).strip()
        
        # 搜索引导访客数
        search_visitors = parse_number(row.get('搜索引导访客数', 0))
        
        # 搜索引导支付转化率
        search_conv = parse_number(row.get('搜索引导支付转化率', 0))
        
        items.append({
            'item_id': item_id,
            'title': title[:80],
            'code': code,
            'visitors_7day': visitors,
            'add_cart': add_cart,
            'sales_7day': sales,
            'sales_amount': sales_amount,
            'orders': orders,
            'stock': 0,  # 导出数据无库存字段，默认0
            'score': score,
            'search_visitors': search_visitors,
            'search_conv': search_conv,
        })
    
    print(f"   ✅ 解析完成: {len(items)} 条商品")
    return items


if __name__ == "__main__":
    import json
    import glob
    from datetime import datetime
    from find_file import find_latest_export
    
    output_dir = Path(__file__).parent.parent / "output"
    
    # 支持命令行参数指定文件
    import argparse
    parser = argparse.ArgumentParser(description='解析生意参谋导出文件')
    parser.add_argument('file', nargs='?', help='导出文件路径（可选）')
    args = parser.parse_args()
    
    # 模糊匹配文件
    file = find_latest_export(user_path=args.file)
    if not file:
        print("❌ 未找到导出文件，请先运行 export_excel.py 或指定路径")
        sys.exit(1)
    
    print(f"📂 使用导出文件: {file.name}")
    
    items = parse_export(file, max_items=300)
    
    print(f"\n前5条:")
    for i, item in enumerate(items[:5]):
        print(f"  {i+1}. {item['title'][:40]}")
        print(f"     ID:{item['item_id']} 访客:{item['visitors_7day']} 销量:{item['sales_7day']} 编码:{item['code']}")
    
    # 保存（模糊文件名：parsed_latest.json，每次覆盖）
    out_file = output_dir / "parsed_latest.json"
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    print(f"\n已保存: {out_file}")
