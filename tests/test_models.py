"""
数据模型测试
验证模型可正确序列化与反序列化
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import (
    SettlementRecord, HisOrder, EmrDiagnosis, AttributionResult
)


def test_settlement_record_to_dict():
    """测试 SettlementRecord 序列化"""
    record = SettlementRecord(
        settle_id="STL001",
        reject_code="RC1001",
        reject_reason="超出适应症",
        amount=1500.0,
        settle_date="2025-01-15"
    )
    data = record.to_dict()
    assert data['settle_id'] == "STL001"
    assert data['reject_code'] == "RC1001"
    assert data['amount'] == 1500.0


def test_settlement_record_from_dict():
    """测试 SettlementRecord 反序列化"""
    data = {
        'settle_id': 'STL002',
        'reject_code': 'RC1002',
        'reject_reason': '限二级以上医疗机构',
        'amount': 2000.0,
        'settle_date': '2025-01-16'
    }
    record = SettlementRecord.from_dict(data)
    assert record.settle_id == 'STL002'
    assert record.amount == 2000.0


def test_his_order_to_dict():
    """测试 HisOrder 序列化"""
    order = HisOrder(
        order_id="ORD001",
        patient_id="P001",
        diagnosis_code="D001",
        item_code="ITEM001",
        order_time="2025-01-10 10:30:00",
        dept="内科"
    )
    data = order.to_dict()
    assert data['order_id'] == "ORD001"
    assert data['patient_id'] == "P001"


def test_emr_diagnosis_to_dict():
    """测试 EmrDiagnosis 序列化"""
    diag = EmrDiagnosis(
        emr_id="EMR001",
        patient_id="P001",
        diagnosis_code="D001",
        diagnosis_time="2025-01-10 09:00:00",
        diagnosis_type="主诊"
    )
    data = diag.to_dict()
    assert data['emr_id'] == "EMR001"
    assert data['diagnosis_type'] == "主诊"


def test_attribution_result_to_dict():
    """测试 AttributionResult 序列化"""
    result = AttributionResult(
        reject_code="RC1001",
        related_orders=["ORD001", "ORD002"],
        related_diagnoses=["EMR001"],
        attribution_note="因使用限二级以上医疗机构项目",
        appeal_draft="申诉材料内容"
    )
    data = result.to_dict()
    assert len(data['related_orders']) == 2
    assert data['attribution_note'] is not None


def test_attribution_result_from_dict():
    """测试 AttributionResult 反序列化"""
    data = {
        'reject_code': 'RC1003',
        'related_orders': ['ORD003'],
        'related_diagnoses': ['EMR002'],
        'attribution_note': '测试归因说明',
        'appeal_draft': None,
        'confidence': 0.85
    }
    result = AttributionResult.from_dict(data)
    assert result.reject_code == 'RC1003'
    assert result.confidence == 0.85


if __name__ == '__main__':
    import pytest
    pytest.main([__file__, '-v'])