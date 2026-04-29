#!/usr/bin/env python3
"""
生意参谋自动导出
通过 Selenium 自动点击导出按钮，下载 Excel 文件
"""

import json
import time
import os
import shutil
from pathlib import Path
from datetime import datetime

sys_path = str(Path(__file__).parent.parent)
import sys
sys.path.insert(0, sys_path)

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from main import get_random_ua


CHROMEDRIVER_PATH = "/opt/homebrew/bin/chromedriver"
COOKIE_FILE = Path(__file__).parent.parent / "cookies" / "taobao_cookies.json"
OUTPUT_DIR = Path(__file__).parent.parent / "output"
DOWNLOAD_DIR = Path(__file__).parent.parent / "downloads"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)


def build_driver(download_dir):
    """构建 Chrome WebDriver，配置自动下载"""
    options = Options()
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument(f"--user-agent={get_random_ua()}")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    
    # 自动化下载配置
    prefs = {
        "download.default_directory": str(download_dir),
        "download.prompt_for_download": False,  # 自动下载不提示
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
        "profile.default_content_settings.popups": 0,
    }
    options.add_experimental_option("prefs", prefs)
    
    service = Service(CHROMEDRIVER_PATH)
    driver = webdriver.Chrome(service=service, options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
    })
    return driver


def load_cookies(driver):
    if not COOKIE_FILE.exists():
        return False
    try:
        cookies = json.load(open(COOKIE_FILE, 'r', encoding='utf-8'))
        driver.get("https://www.taobao.com")
        time.sleep(1)
        for cookie in cookies:
            try:
                driver.add_cookie({
                    'name': cookie.get('name'),
                    'value': cookie.get('value'),
                    'domain': cookie.get('domain', '.taobao.com'),
                    'path': cookie.get('path', '/'),
                })
            except:
                pass
        driver.refresh()
        time.sleep(2)
        return True
    except:
        return False


def switch_to_7days(driver):
    """切换到近7天日期范围"""
    print("   切换到近7天...")
    try:
        # 滚动到页面顶部，让按钮可见
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)
        
        # 点击"7天"按钮
        btn_7d = driver.find_element(By.XPATH, '//button[contains(.,"7天")]')
        driver.execute_script("arguments[0].click();", btn_7d)
        print("   ✅ 已点击 7天")
        
        # 等待数据重新加载
        time.sleep(5)
        
        # 确认已选中（应该有 ant-btn-primary）
        cls = btn_7d.get_attribute('class') or ''
        if 'primary' in cls:
            print("   ✅ 7天 已选中")
        
        return True
    except Exception as e:
        print(f"   ⚠️ 切换7天失败: {e}")
        return False


def find_and_click_export(driver, timeout=10):
    """
    查找并点击导出按钮
    返回下载的文件路径
    """
    # 记录下载前的文件列表
    before_files = set(DOWNLOAD_DIR.iterdir())
    
    print("   查找导出按钮...")
    
    # 直接找"下载"按钮（商品排行榜页）
    export_btn = None
    try:
        # 精确找下载按钮（两个class都有）
        export_btn = driver.find_element(By.CSS_SELECTOR, 'a.sycm-traced-download-text')
        print(f"   ✅ 找到下载按钮")
    except:
        # 备选：找包含"下载"文字的链接
        try:
            export_btn = driver.find_element(By.XPATH, '//a[contains(.,"下载")]')
            print(f"   ✅ 找到下载按钮（备选）")
        except:
            pass
    
    if not export_btn:
        # 保存页面截图调试
        debug_img = OUTPUT_DIR / "export_debug.png"
        driver.save_screenshot(str(debug_img))
        print(f"   ⚠️ 未找到导出按钮，已截图: {debug_img}")
        return None
    
    # 点击下载
    try:
        driver.execute_script("arguments[0].click();", export_btn)
        print("   ✅ 点击下载")
    except:
        export_btn.click()
    
    # 等待弹窗出现
    time.sleep(3)
    
    # 检查是否有导出确认弹窗
    try:
        # 查找"确认"或"导出"按钮
        confirm_btn = driver.find_element(By.XPATH, 
            '//button[contains(text(),"确认")] | //button[contains(text(),"导出")] | //span[contains(text(),"确认")]/..')
        confirm_btn.click()
        print("   ✅ 确认导出")
        time.sleep(2)
    except:
        pass
    
    # 等待下载完成（检查新文件出现）
    print("   等待文件下载...")
    timeout_secs = timeout
    while timeout_secs > 0:
        after_files = set(DOWNLOAD_DIR.iterdir())
        new_files = after_files - before_files
        if new_files:
            new_file = list(new_files)[0]
            if new_file.suffix in ['.xlsx', '.xls', '.csv']:
                print(f"   ✅ 下载完成: {new_file.name}")
                return new_file
        time.sleep(1)
        timeout_secs -= 1
    
    print("   ⚠️ 下载超时")
    return None


def auto_export():
    """自动导出主函数"""
    print("=" * 60)
    print("📥 生意参谋自动导出")
    print("=" * 60)
    
    # 清理旧下载
    for f in DOWNLOAD_DIR.glob("*"):
        try:
            f.unlink()
        except:
            pass
    
    # 启动浏览器
    print("\n1. 启动浏览器...")
    driver = build_driver(DOWNLOAD_DIR)
    print("   ✅ 浏览器已启动")
    
    # 加载 Cookie
    print("\n2. 加载 Cookie...")
    if not COOKIE_FILE.exists():
        print("   ❌ Cookie 文件不存在")
        driver.quit()
        return None
    load_cookies(driver)
    print("   ✅ Cookie 加载成功")
    
    # 访问商品排行
    print("\n3. 前往商品排行榜...")
    driver.get("https://sycm.taobao.com/cc/item_rank")
    time.sleep(8)
    
    # 等待页面加载
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'tbody tr'))
        )
        print("   ✅ 表格已加载")
    except:
        pass
    
    # 切换到近7天
    print("\n4. 切换到近7天...")
    switch_to_7days(driver)
    
    # 等待下载按钮出现（数据刷新后才渲染）
    print("   等待下载按钮渲染...")
    time.sleep(5)
    
    # 滚动到页面顶部（让下载按钮可见）
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    
    # 查找并点击下载
    print("\n5. 点击下载...")
    download_file = find_and_click_export(driver, timeout=60)
    
    driver.quit()
    
    if download_file:
        # 复制到 output 目录（时间戳文件 + latest副本供模糊匹配）
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        dest_name = f"sycm_export_{timestamp}{download_file.suffix}"
        dest_path = OUTPUT_DIR / dest_name
        shutil.copy(download_file, dest_path)
        # 同时保存一份 latest 副本
        latest_path = OUTPUT_DIR / "sycm_export_latest.xls"
        shutil.copy(download_file, latest_path)
        print(f"\n✅ 导出成功！")
        print(f"   文件: {dest_path}")
        print(f"   Latest: {latest_path}")
        return dest_path
    else:
        print("\n⚠️ 导出失败")
        return None


if __name__ == "__main__":
    result = auto_export()
    if result:
        print(f"\n📁 导出文件: {result}")
