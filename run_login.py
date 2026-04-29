#!/usr/bin/env python3
"""强制触发淘宝登录，获取新Cookie"""
import sys
import os
os.chdir('/Users/junny/.openclaw/skills/taobao_88')
sys.path.insert(0, '/Users/junny/.openclaw/skills/taobao_88')

from scripts.auto_crawler import login_and_save_cookies

if __name__ == '__main__':
    print("🚀 启动浏览器，请在新窗口中登录淘宝...")
    login_and_save_cookies()
    print("✅ Cookie已保存")
