#!/usr/bin/env python3
"""
生意参谋 Selenium 爬虫
通过 Chrome 自动化抓取商品数据，支持翻页
"""

import json
import time
import re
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
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def build_driver(headless=False):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument(f"--user-agent={get_random_ua()}")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    
    service = Service(CHROMEDRIVER_PATH)
    driver = webdriver.Chrome(service=service, options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
    })
    return driver


def load_cookies(driver):
    """加载本地 Cookie"""
    if not COOKIE_FILE.exists():
        return False
    try:
        with open(COOKIE_FILE, 'r', encoding='utf-8') as f:
            cookies = json.load(f)
        
        # 必须先访问域名才能注入 Cookie
        driver.get("https://www.taobao.com")
        time.sleep(2)
        
        for cookie in cookies:
            # 过滤无效字段
            c = {
                'name': cookie.get('name'),
                'value': cookie.get('value'),
                'domain': cookie.get('domain', '.taobao.com'),
                'path': cookie.get('path', '/'),
            }
            if 'expiry' in cookie:
                c['expiry'] = int(cookie['expiry'])
            try:
                driver.add_cookie(c)
            except:
                pass
        
        driver.refresh()
        time.sleep(3)
        return True
    except Exception as e:
        print(f"   ⚠️ Cookie 加载失败: {e}")
        return False

def save_driver_cookies(driver):
    """保存当前浏览器的 Cookie 到本地"""
    COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)
    cookies = driver.get_cookies()
    with open(COOKIE_FILE, 'w', encoding='utf-8') as f:
        json.dump(cookies, f, ensure_ascii=False, indent=2)
    print(f"   ✅ Cookie 已保存: {COOKIE_FILE.name}")


def parse_number(text):
    if not text:
        return 0
    text = text.replace(',', '').replace('%', '')
    match = re.search(r'[\d.]+', str(text))
    return int(float(match.group())) if match else 0


def wait_for_table(driver, timeout=20):
    """等待表格渲染"""
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'tbody tr'))
        )
        return True
    except:
        return False


def crawl(max_items=100, headless=False):
    """
    主爬取函数
    
    Args:
        max_items: 最大抓取数量
        headless: 是否无头模式
    
    Returns:
        list: 商品数据列表
    """
    print("=" * 60)
    print("🏪 生意参谋数据爬虫")
    print("=" * 60)
    
    driver = build_driver(headless=headless)
    
    # 加载 Cookie 或 引导登录
    print("\n1. 检查登录状态...")
    logged_in = False
    if COOKIE_FILE.exists():
        logged_in = load_cookies(driver)
    
    if not logged_in:
        print("   ⚠️ 未登录或 Cookie 已过期，正在弹出浏览器引导登录...")
        # 强制显示窗口进行登录
        if headless:
            driver.quit()
            driver = build_driver(headless=False)
        
        driver.get("https://login.taobao.com/member/login.jhtml?redirectURL=https%3A%2F%2Fsycm.taobao.com%2F")
        print("   👉 请在弹出的浏览器中完成登录，程序将自动检测登录状态...")
        
        # 轮询检测是否进入了生意参谋
        retry_count = 0
        while retry_count < 60: # 最多等待 5 分钟
            if "sycm.taobao.com" in driver.current_url:
                print("   🎉 检测到登录成功！正在保存 Cookie...")
                time.sleep(3)
                save_driver_cookies(driver)
                logged_in = True
                break
            time.sleep(5)
            retry_count += 1
        
        if not logged_in:
            print("   ❌ 登录超时，请手动重启程序")
            driver.quit()
            return []
    else:
        print("   ✅ Cookie 加载成功")
    
    # 访问生意参谋商品排行榜
    print("\n2. 前往生意参谋商品排行榜...")
    url = "https://sycm.taobao.com/cc/item_rank"
    driver.get(url)
    time.sleep(8)
    
    # 等待表格加载
    wait_for_table(driver, timeout=15)
    time.sleep(3)
    
    print(f"   当前URL: {driver.current_url}")
    
    # 滚动加载
    for _ in range(3):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(1)
    
    all_items = []
    page = 1
    max_pages = 30
    
    while len(all_items) < max_items and page <= max_pages:
        print(f"\n3. 第 {page} 页 (已获取 {len(all_items)}/{max_items})...")
        
        # 等待当前页数据加载
        time.sleep(3)
        
        # 滚动使表格可见
        driver.execute_script("window.scrollTo(0, 300);")
        time.sleep(1)
        
        # 获取所有行
        rows = driver.find_elements(By.CSS_SELECTOR, 'tbody tr')
        
        if not rows:
            # 保存调试
            debug_file = OUTPUT_DIR / f"debug_p{page}.html"
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write(driver.page_source)
            print(f"   ⚠️ 未找到行，保存: {debug_file}")
            break
        
        print(f"   找到 {len(rows)} 行")
        
        page_items = 0
        for row in rows:
            try:
                cells = row.find_elements(By.CSS_SELECTOR, 'td')
                if not cells or len(cells) < 6:
                    continue
                
                # 商品ID（从 cell[0] 提取，格式: ID:1234567890123）
                item_id = ''
                try:
                    cell0_text = cells[0].text
                    if 'ID:' in cell0_text:
                        item_id = cell0_text.split('ID:')[1].split()[0]
                except:
                    pass
                
                if not item_id:
                    continue
                
                # 标题（cell[0] 第一行）
                title_lines = cells[0].text.split('\n')
                title = title_lines[0].split('ID:')[0].strip() if title_lines else ''
                
                # 访客数（cell[2]，如 "590.52 | -")
                visitors = parse_number(cells[2].text)
                
                # 销量（cell[5]，如 "380 | +7.65%"）
                sales = parse_number(cells[5].text)
                
                # 加购（cell[6]，如 "2 | -"）
                add_cart = parse_number(cells[6].text)
                
                all_items.append({
                    'item_id': item_id,
                    'title': title[:80],
                    'sales_7day': sales,
                    'visitors_7day': visitors,
                    'stock': 0,  # 商品排行页没有库存
                    'add_cart': add_cart,
                })
                page_items += 1
                
                if len(all_items) >= max_items:
                    break
                    
            except Exception as e:
                pass
        
        print(f"   本页提取 {page_items} 条商品")
        
        if len(all_items) >= max_items:
            break
        
        # 翻页 - 用 JavaScript 点击下一页
        page += 1
        try:
            # 滚动到页面底部
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)
            
            # 尝试多种方式点击下一页
            clicked = False
            
            # 方式1：找"下一页"文字的按钮
            try:
                next_btns = driver.find_elements(By.XPATH, 
                    '//button[contains(text(),"下一页")] | //a[contains(text(),"下一页")] | //span[contains(text(),"下一页")]/..')
                for btn in next_btns:
                    parent = btn
                    try:
                        parent = btn.find_element(By.XPATH, '..')
                    except:
                        pass
                    cls = parent.get_attribute('class') or ''
                    if 'disabled' in cls or 'ant-pagination-item-disabled' in cls:
                        print("   ⚠️ 已是最后一页")
                        raise StopIteration
                    # JS 点击绕过某些限制
                    driver.execute_script("arguments[0].click();", btn)
                    clicked = True
                    break
            except StopIteration:
                break
            except:
                pass
            
            # 方式2：找 ant-pagination-next
            if not clicked:
                try:
                    # 找"下一页"按钮（li.ant-pagination-next）
                    next_li = driver.find_element(By.CSS_SELECTOR, 
                        'li.ant-pagination-next:not(.ant-pagination-disabled)')
                    # 点击里面的 a 或 span
                    try:
                        inner = next_li.find_element(By.CSS_SELECTOR, 'a, span')
                        driver.execute_script("arguments[0].click();", inner)
                    except:
                        driver.execute_script("arguments[0].click();", next_li)
                    clicked = True
                except NoSuchElementException:
                    # 没有下一页了
                    print("   ⚠️ 已到最后一页")
                    break
                except:
                    pass
            
            if not clicked:
                print("   ⚠️ 未找到下一页按钮")
                break
            
            print(f"   点击翻页，等待渲染...")
            time.sleep(4)  # 等待页面渲染
            
        except StopIteration:
            break
        except Exception as e:
            print(f"   ⚠️ 翻页失败: {e}")
            break
    
    driver.quit()
    print(f"\n✅ 抓取完成：共 {len(all_items)} 条")
    return all_items


def save_items(items, prefix="sycm"):
    """保存抓取结果"""
    if not items:
        return None
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    json_file = OUTPUT_DIR / f"{prefix}_{ts}.json"
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    return json_file


if __name__ == "__main__":
    items = crawl(max_items=100, headless=False)
    
    if items:
        json_file = save_items(items)
        print(f"   保存: {json_file}")
    else:
        print("\n⚠️ 未获取到数据")
