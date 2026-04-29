import logging
import datetime
from pathlib import Path
from .models import AppConfig
from .repository import fetch_weather_data, load_local_biz_data, load_sg_price_table, save_analysis_report
from .service import run_analysis_logic

logger = logging.getLogger(__name__)

def check_quota():
    """配额拦截器 (Mock实现，实际会对接全局 usage_limiter)"""
    # TODO: 对接 ~/.openclaw/usage_stats.json 检查
    logger.info("Checking AI usage quota... OK")
    return True

def run_selection_pipeline(config_data: dict):
    """
    淘宝超级88选品全流程流水线
    """
    # 1. 安全拦截
    if not check_quota():
        raise Exception("QuotaExceeded: AI使用量已达上限")

    logger.info("=== 启动淘宝超级88选品分析 (新架构) ===")
    
    # 2. 数据获取 (Repository)
    weather = fetch_weather_data(config_data['settings']['city'])
    raw_products = load_local_biz_data(config_data['paths']['biz_data_dirs'])
    sg_id_map, sg_code_map = load_sg_price_table(config_data['paths']['sg_price_table'])
    
    if not raw_products:
        logger.warning("未获取到商品数据，流程终止")
        return None

    # 3. 业务处理 (Service)
    scored_list = run_analysis_logic(
        raw_products, 
        weather, 
        config_data['settings']['weights'],
        sg_id_map,
        sg_code_map
    )

    # 4. 结果输出 (Repository)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"超级88选品_{ts}.xlsx"
    output_path = Path(__file__).parent / "output" / filename
    
    # 转换为 DataFrame 导出
    import pandas as pd
    df = pd.DataFrame([res.dict() for res in scored_list])
    save_analysis_report(df, str(output_path))
    
    logger.info(f"✅ 处理完成! 结果已保存至: {output_path}")
    return str(output_path)
