#!/bin/bash
# 淘宝C店超级88选品工具 - Mac版一键运行
set -e

cd "$(dirname "$0")"

echo "============================================================"
echo "淘宝C店活动报名工具（超级88选品）"
echo "============================================================"
echo ""

# 检查Python
if ! command -v python3 &> /dev/null; then
    echo "[错误] 未安装Python3"
    exit 1
fi

# 创建虚拟环境（如需要）
if [ ! -d "venv" ]; then
    echo "[1/4] 创建虚拟环境..."
    python3 -m venv venv
    source venv/bin/activate
    echo "[安装依赖] openpyxl pandas xlrd selenium"
    pip install openpyxl pandas xlrd selenium -q
else
    source venv/bin/activate
fi

# 导出数据
echo ""
echo "[2/4] 自动导出生意参谋数据..."
python3 scripts/export_excel.py

# 解析数据
echo ""
echo "[3/4] 解析导出文件..."
python3 scripts/parse_export.py

# 生成报表
echo ""
echo "[4/4] 生成评分报表..."
python3 -c "
import sys, datetime, json, glob
from main import load_sg_price_table, process_data, export_to_excel

files = sorted(glob.glob('output/parsed_*.json'), key=lambda p: __import__('os').path.getmtime(p))
if not files:
    print('[错误] 未找到解析数据')
    sys.exit(1)
data = json.load(open(files[-1]))
sg_i, sg_c = load_sg_price_table('sg_price_table.xls')
df, _ = process_data(data, None, sg_i, sg_c)
fp = export_to_excel(df, f'taobao_88_products_{datetime.datetime.now():%Y%m%d_%H%M%S}.xlsx')
print(f'[OK] {fp}')
"

echo ""
echo "============================================================"
echo "完成！报表已生成在 output 目录"
echo "============================================================"
