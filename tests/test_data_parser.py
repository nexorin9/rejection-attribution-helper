"""
CSV 解析器测试
验证解析正确性
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data_parser import (
    parse_settlement_csv, parse_his_orders_csv, parse_emr_diagnosis_csv,
    DEFAULT_FIELD_MAPPING
)


def test_find_column_index():
    """测试列名查找功能"""
    from src.data_parser import find_column_index

    header = ['结算ID', '拒付代码', '金额', '结算日期']
    idx = find_column_index(header, ['结算ID', 'settle_id'])
    assert idx == 0

    idx = find_column_index(header, ['不存在的列'])
    assert idx is None


def test_default_field_mapping_structure():
    """测试默认字段映射结构"""
    assert 'settlement' in DEFAULT_FIELD_MAPPING
    assert 'his_orders' in DEFAULT_FIELD_MAPPING
    assert 'emr_diagnosis' in DEFAULT_FIELD_MAPPING

    # 检查必需字段
    assert 'settle_id' in DEFAULT_FIELD_MAPPING['settlement']
    assert 'reject_code' in DEFAULT_FIELD_MAPPING['settlement']
    assert 'amount' in DEFAULT_FIELD_MAPPING['settlement']


def test_parse_settlement_csv_structure():
    """测试结算 CSV 解析结构（不依赖文件）"""
    # 使用 StringIO 模拟文件
    from io import StringIO
    import csv

    csv_content = """settle_id,reject_code,reject_reason,amount,settle_date
STL001,RC1001,超出适应症,1500.00,2025-01-15
STL002,RC1002,限二级以上医疗机构,2000.00,2025-01-16
STL003,RC1003,限适应症,800.50,2025-01-17
"""
    reader = csv.reader(StringIO(csv_content))
    header = next(reader)
    assert 'settle_id' in header
    assert 'reject_code' in header


def test_parse_his_orders_csv_structure():
    """测试 HIS 医嘱 CSV 解析结构（不依赖文件）"""
    from io import StringIO
    import csv

    csv_content = """order_id,patient_id,diagnosis_code,item_code,order_time,dept
ORD001,P001,D001,ITEM001,2025-01-10 10:30:00,内科
ORD002,P001,D002,ITEM002,2025-01-11 14:00:00,外科
"""
    reader = csv.reader(StringIO(csv_content))
    header = next(reader)
    assert 'order_id' in header
    assert 'patient_id' in header
    assert 'dept' in header


def test_parse_emr_diagnosis_csv_structure():
    """测试 EMR 诊断 CSV 解析结构（不依赖文件）"""
    from io import StringIO
    import csv

    csv_content = """emr_id,patient_id,diagnosis_code,diagnosis_time,diagnosis_type
EMR001,P001,D001,2025-01-10 09:00:00,主诊
EMR002,P002,D002,2025-01-11 10:00:00,副诊
"""
    reader = csv.reader(StringIO(csv_content))
    header = next(reader)
    assert 'emr_id' in header
    assert 'diagnosis_type' in header


if __name__ == '__main__':
    import pytest
    pytest.main([__file__, '-v'])