#!/usr/bin/env python3
"""强制触发淘宝登录，获取新Cookie"""
import json
import time
import sys
import os

from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

CHROMEDRIVER_PATH = "/opt/homebrew/bin/chromedriver"
COOKIE_FILE = Path(__file__).parent / "cookies" / "taobao_cookies.json"

def build_driver(headless=False):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    service = Service(executable_path=CHROMEDRIVER_PATH)
    driver = webdriver.Chrome(service=service, options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
    })
    return driver

def wait_for_manual_login(driver, timeout=120):
    """打开淘宝登录页，等待用户手动登录"""
    print(f"\n🔐 打开淘宝登录页...（等待最多 {timeout} 秒让用户登录）")
    driver.get("https://login.taobao.com")
    
    # 等待用户登录成功（检测cookie中有登录态）
    start = time.time()
    while time.time() - start < timeout:
        cookies = driver.get_cookies()
        # 检查是否有登录态cookie（如 BIDUPSID 等）
        if any(c['name'] in ('BIDUPSID', 'BAIDU_ID', '_tb_token_', 'cookie1') for c in cookies):
            print(f"   ✅ 检测到登录态！")
            break
        time.sleep(2)
    else:
        print(f"   ⚠️ 等待超时，请确认是否登录成功")
    
    return driver.get_cookies()

def save_cookies(cookies, filename):
    """保存cookies到文件"""
    COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)
    # 只保留 name, value, domain, path
    simplified = [
        {'name': c['name'], 'value': c['value'], 'domain': c.get('domain', '.taobao.com'), 'path': c.get('path', '/')}
        for c in cookies if c['name'] and c['value']
    ]
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(simplified, f, ensure_ascii=False, indent=2)
    print(f"   ✅ 已保存 {len(simplified)} 条 Cookie 到 {filename}")

if __name__ == '__main__':
    driver = build_driver(headless=False)
    try:
        cookies = wait_for_manual_login(driver, timeout=120)
        if cookies:
            save_cookies(cookies, COOKIE_FILE)
            print(f"\n🎉 登录完成！可以重新运行 main.py 了")
        else:
            print(f"\n⚠️ 未获取到 Cookie，请重试")
    finally:
        driver.quit()
