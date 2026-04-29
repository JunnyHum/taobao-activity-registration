#!/usr/bin/env python3
"""
文件模糊匹配工具
在桌面/下载/输出目录搜索匹配文件，优先用户提供路径
"""

import os
import glob
from pathlib import Path


SEARCH_PATHS = [
    Path.home() / "Downloads",
    Path.home() / "Desktop",
]


def find_latest_export(keyword="sycm_export", ext="xls", user_path=None):
    """
    查找最新的导出文件
    
    Args:
        keyword: 文件名关键词
        ext: 扩展名
        user_path: 用户指定路径（优先使用）
    
    Returns:
        Path 或 None
    """
    # 用户指定路径
    if user_path:
        p = Path(user_path)
        if p.exists():
            print(f"   📂 使用用户指定: {p}")
            return p
        else:
            print(f"   ⚠️ 用户路径不存在: {p}")
    
    # 搜索桌面/下载
    candidates = []
    for base_dir in SEARCH_PATHS:
        if not base_dir.exists():
            continue
        pattern = f"*{keyword}*.{ext}"
        for p in base_dir.glob(pattern):
            if p.is_file():
                candidates.append(p)
    
    if candidates:
        # 按修改时间排序，取最新
        latest = sorted(candidates, key=lambda p: p.stat().st_mtime)[-1]
        print(f"   📂 找到文件: {latest.name}")
        return latest
    
    # 搜索 output 目录
    output_dir = Path(__file__).parent.parent / "output"
    if output_dir.exists():
        latest = output_dir / "sycm_export_latest.xls"
        if latest.exists():
            print(f"   📂 使用 latest: {latest}")
            return latest
        
        pattern = str(output_dir / f"*{keyword}*.{ext}")
        files = sorted(glob.glob(pattern), key=lambda p: __import__('os').path.getmtime(p))
        if files:
            print(f"   📂 使用 output: {Path(files[-1]).name}")
            return Path(files[-1])
    
    return None


def find_latest_parsed(user_path=None):
    """查找最新的解析后数据"""
    if user_path:
        p = Path(user_path)
        if p.exists():
            return p
    
    output_dir = Path(__file__).parent.parent / "output"
    latest = output_dir / "parsed_latest.json"
    if latest.exists():
        return latest
    
    files = sorted(output_dir.glob("parsed_*.json"), 
                   key=lambda p: p.stat().st_mtime)
    return Path(files[-1]) if files else None
