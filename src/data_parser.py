"""
CSV 双通道解析器
解析医保结算回传 CSV、HIS 医嘱 CSV、电子病历诊断 CSV，支持字段映射配置化
"""
import csv
from typing import List, Optional, Dict, Any
from datetime import datetime
from pathlib import Path

from src.models import SettlementRecord, HisOrder, EmrDiagnosis


# 默认列名映射（最常见的医院字段名）
DEFAULT_FIELD_MAPPING = {
    'settlement': {
        'settle_id': ['settle_id', '结算ID', '结算记录ID', 'id'],
        'reject_code': ['reject_code', '拒付代码', '拒付编码', 'code'],
        'reject_reason': ['reject_reason', '拒付原因', '原因'],
        'amount': ['amount', '金额', '拒付金额'],
        'settle_date': ['settle_date', '结算日期', '日期']
    },
    'his_orders': {
        'order_id': ['order_id', '医嘱ID', '医嘱编号'],
        'patient_id': ['patient_id', '患者ID', 'patient'],
        'diagnosis_code': ['diagnosis_code', '诊断代码', 'diag_code'],
        'item_code': ['item_code', '项目代码', 'item'],
        'order_time': ['order_time', '医嘱时间', '时间'],
        'dept': ['dept', '科室', 'department']
    },
    'emr_diagnosis': {
        'emr_id': ['emr_id', '病历ID', '病历编号'],
        'patient_id': ['patient_id', '患者ID', 'patient'],
        'diagnosis_code': ['diagnosis_code', '诊断代码', 'diag_code'],
        'diagnosis_time': ['diagnosis_time', '诊断时间', '时间'],
        'diagnosis_type': ['diagnosis_type', '诊断类型', '类型']
    }
}


def find_column_index(header_row: List[str], possible_names: List[str]) -> Optional[int]:
    """在表头行中查找匹配的列名索引"""
    for idx, col in enumerate(header_row):
        col_lower = col.strip().lower()
        for name in possible_names:
            if name.lower() == col_lower or name.lower() in col_lower:
                return idx
    return None


def load_field_mapping_from_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """从配置文件加载字段映射"""
    if config_path and Path(config_path).exists():
        import yaml
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
            return config.get('field_mapping', DEFAULT_FIELD_MAPPING)
    return DEFAULT_FIELD_MAPPING


def parse_settlement_csv(path: str, field_mapping: Optional[Dict[str, Any]] = None) -> List[SettlementRecord]:
    """
    解析医保结算回传 CSV 文件

    Args:
        path: CSV 文件路径
        field_mapping: 字段映射配置（可选）

    Returns:
        SettlementRecord 列表
    """
    mapping = field_mapping or DEFAULT_FIELD_MAPPING['settlement']
    records = []

    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        header = next(reader)

        # 查找各字段列索引
        col_indices = {
            'settle_id': find_column_index(header, mapping['settle_id']),
            'reject_code': find_column_index(header, mapping['reject_code']),
            'reject_reason': find_column_index(header, mapping['reject_reason']),
            'amount': find_column_index(header, mapping['amount']),
            'settle_date': find_column_index(header, mapping['settle_date'])
        }

        # 验证必要字段
        missing_cols = [k for k, v in col_indices.items() if v is None]
        if missing_cols:
            raise ValueError(f"缺少必要字段: {missing_cols}")

        for row_idx, row in enumerate(reader):
            if not row or all(cell.strip() == '' for cell in row):
                continue  # 跳过空行

            try:
                data = {
                    'settle_id': row[col_indices['settle_id']].strip(),
                    'reject_code': row[col_indices['reject_code']].strip(),
                    'reject_reason': row[col_indices['reject_reason']].strip(),
                    'amount': float(row[col_indices['amount']].strip()),
                    'settle_date': row[col_indices['settle_date']].strip()
                }
                records.append(SettlementRecord(**data))
            except (ValueError, IndexError) as e:
                # 跳过解析失败的行，记录日志
                print(f"Warning: 第 {row_idx + 2} 行解析失败: {e}")
                continue

    return records


def parse_his_orders_csv(path: str, field_mapping: Optional[Dict[str, Any]] = None) -> List[HisOrder]:
    """
    解析 HIS 医嘱 CSV 文件

    Args:
        path: CSV 文件路径
        field_mapping: 字段映射配置（可选）

    Returns:
        HisOrder 列表
    """
    mapping = field_mapping or DEFAULT_FIELD_MAPPING['his_orders']
    records = []

    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        header = next(reader)

        col_indices = {
            'order_id': find_column_index(header, mapping['order_id']),
            'patient_id': find_column_index(header, mapping['patient_id']),
            'diagnosis_code': find_column_index(header, mapping['diagnosis_code']),
            'item_code': find_column_index(header, mapping['item_code']),
            'order_time': find_column_index(header, mapping['order_time']),
            'dept': find_column_index(header, mapping['dept'])
        }

        missing_cols = [k for k, v in col_indices.items() if v is None]
        if missing_cols:
            raise ValueError(f"缺少必要字段: {missing_cols}")

        for row_idx, row in enumerate(reader):
            if not row or all(cell.strip() == '' for cell in row):
                continue

            try:
                # 处理可选字段为空的情况
                data = {
                    'order_id': row[col_indices['order_id']].strip(),
                    'patient_id': row[col_indices['patient_id']].strip(),
                    'diagnosis_code': row[col_indices['diagnosis_code']].strip() if col_indices['diagnosis_code'] is not None and row[col_indices['diagnosis_code']].strip() else None,
                    'item_code': row[col_indices['item_code']].strip(),
                    'order_time': row[col_indices['order_time']].strip(),
                    'dept': row[col_indices['dept']].strip() if col_indices['dept'] is not None and row[col_indices['dept']].strip() else None
                }
                records.append(HisOrder(**data))
            except (ValueError, IndexError) as e:
                print(f"Warning: 第 {row_idx + 2} 行解析失败: {e}")
                continue

    return records


def parse_emr_diagnosis_csv(path: str, field_mapping: Optional[Dict[str, Any]] = None) -> List[EmrDiagnosis]:
    """
    解析电子病历诊断 CSV 文件

    Args:
        path: CSV 文件路径
        field_mapping: 字段映射配置（可选）

    Returns:
        EmrDiagnosis 列表
    """
    mapping = field_mapping or DEFAULT_FIELD_MAPPING['emr_diagnosis']
    records = []

    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        header = next(reader)

        col_indices = {
            'emr_id': find_column_index(header, mapping['emr_id']),
            'patient_id': find_column_index(header, mapping['patient_id']),
            'diagnosis_code': find_column_index(header, mapping['diagnosis_code']),
            'diagnosis_time': find_column_index(header, mapping['diagnosis_time']),
            'diagnosis_type': find_column_index(header, mapping['diagnosis_type'])
        }

        missing_cols = [k for k, v in col_indices.items() if v is None]
        if missing_cols:
            raise ValueError(f"缺少必要字段: {missing_cols}")

        for row_idx, row in enumerate(reader):
            if not row or all(cell.strip() == '' for cell in row):
                continue

            try:
                data = {
                    'emr_id': row[col_indices['emr_id']].strip(),
                    'patient_id': row[col_indices['patient_id']].strip(),
                    'diagnosis_code': row[col_indices['diagnosis_code']].strip(),
                    'diagnosis_time': row[col_indices['diagnosis_time']].strip(),
                    'diagnosis_type': row[col_indices['diagnosis_type']].strip() if col_indices['diagnosis_type'] is not None and row[col_indices['diagnosis_type']].strip() else None
                }
                records.append(EmrDiagnosis(**data))
            except (ValueError, IndexError) as e:
                print(f"Warning: 第 {row_idx + 2} 行解析失败: {e}")
                continue

    return records