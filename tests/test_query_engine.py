"""
医嘱-诊断关联查询引擎测试
"""
import pytest
from datetime import datetime
from src.models import SettlementRecord, HisOrder, EmrDiagnosis
from src.attribution_engine.query_engine import (
    QueryEngine,
    match_orders_by_time_window,
    match_diagnoses_by_time_window
)


class TestQueryEngine:
    """QueryEngine 测试类"""

    def test_init(self):
        """测试引擎初始化"""
        engine = QueryEngine()
        assert engine.order_time_window_days == 7
        assert engine.diagnosis_time_window_days == 30

        engine = QueryEngine(order_time_window_days=14, diagnosis_time_window_days=60)
        assert engine.order_time_window_days == 14
        assert engine.diagnosis_time_window_days == 60

    def test_match_orders_by_time_window(self):
        """测试医嘱时间窗口匹配"""
        engine = QueryEngine()

        settlement = SettlementRecord(
            settle_id='S001',
            reject_code='限适应症',
            reject_reason='test',
            amount=1000.0,
            settle_date='2024-03-15'
        )

        orders = [
            HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                     item_code='I001', order_time='2024-03-10', dept='内科'),
            HisOrder(order_id='O002', patient_id='P001', diagnosis_code='D001',
                     item_code='I002', order_time='2024-03-12', dept='内科'),
            HisOrder(order_id='O003', patient_id='P002', diagnosis_code='D002',
                     item_code='I003', order_time='2024-03-20', dept='外科'),
            # 超出时间窗口（7天）
            HisOrder(order_id='O004', patient_id='P001', diagnosis_code='D001',
                     item_code='I004', order_time='2024-03-01', dept='内科'),
            # 刚好在边界（7天）
            HisOrder(order_id='O005', patient_id='P001', diagnosis_code='D001',
                     item_code='I005', order_time='2024-03-08', dept='内科'),
        ]

        matched = engine.match_orders_by_time_window(settlement, orders, 7)

        # 应该在时间窗口内的：O001(3/10, 5天), O002(3/12, 3天), O003(3/20, 5天), O005(3/8, 7天边界)
        assert len(matched) == 4
        order_ids = [o.order_id for o in matched]
        assert 'O001' in order_ids
        assert 'O002' in order_ids
        assert 'O003' in order_ids  # 3/20距3/15为5天，在7天窗口内
        assert 'O005' in order_ids  # 3/8距3/15为7天，刚好在边界
        assert 'O004' not in order_ids  # 3/01距3/15为14天，超出7天窗口

    def test_match_diagnoses_by_time_window(self):
        """测试诊断时间窗口匹配"""
        engine = QueryEngine()

        settlement = SettlementRecord(
            settle_id='S001',
            reject_code='限适应症',
            reject_reason='test',
            amount=1000.0,
            settle_date='2024-03-15'
        )

        diagnoses = [
            EmrDiagnosis(emr_id='E001', patient_id='P001', diagnosis_code='D001',
                        diagnosis_time='2024-03-01', diagnosis_type='主诊'),
            EmrDiagnosis(emr_id='E002', patient_id='P001', diagnosis_code='D001',
                        diagnosis_time='2024-03-14', diagnosis_type='主诊'),
            EmrDiagnosis(emr_id='E003', patient_id='P002', diagnosis_code='D002',
                        diagnosis_time='2024-03-20', diagnosis_type='主诊'),
            # 超出30天窗口
            EmrDiagnosis(emr_id='E004', patient_id='P001', diagnosis_code='D001',
                        diagnosis_time='2024-02-01', diagnosis_type='主诊'),
        ]

        matched = engine.match_diagnoses_by_time_window(settlement, diagnoses, 30)

        # 应该在30天窗口内的：E001(3/1), E002(3/14), E003(3/20)
        assert len(matched) == 3
        emr_ids = [d.emr_id for d in matched]
        assert 'E001' in emr_ids
        assert 'E002' in emr_ids
        assert 'E003' in emr_ids
        assert 'E004' not in emr_ids  # 2/01 超出30天窗口

    def test_match_by_patient_and_time(self):
        """测试综合匹配"""
        engine = QueryEngine()

        settlement = SettlementRecord(
            settle_id='S001',
            reject_code='限适应症',
            reject_reason='test',
            amount=1000.0,
            settle_date='2024-03-15'
        )

        orders = [
            HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                     item_code='I001', order_time='2024-03-10', dept='内科'),
        ]

        diagnoses = [
            EmrDiagnosis(emr_id='E001', patient_id='P001', diagnosis_code='D001',
                         diagnosis_time='2024-03-08', diagnosis_type='主诊'),
        ]

        matched_orders, matched_diagnoses = engine.match_by_patient_and_time(
            settlement, orders, diagnoses
        )

        assert len(matched_orders) == 1
        assert matched_orders[0].order_id == 'O001'
        assert len(matched_diagnoses) == 1
        assert matched_diagnoses[0].emr_id == 'E001'

    def test_batch_match_orders(self):
        """测试批量医嘱匹配"""
        engine = QueryEngine()

        settlements = [
            SettlementRecord(
                settle_id='S001',
                reject_code='限适应症',
                reject_reason='test',
                amount=1000.0,
                settle_date='2024-03-15'
            ),
            SettlementRecord(
                settle_id='S002',
                reject_code='限二级',
                reject_reason='test',
                amount=2000.0,
                settle_date='2024-03-20'
            ),
        ]

        orders = [
            HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                     item_code='I001', order_time='2024-03-10', dept='内科'),
            HisOrder(order_id='O002', patient_id='P002', diagnosis_code='D002',
                     item_code='I002', order_time='2024-03-18', dept='外科'),
        ]

        result = engine.batch_match_orders(settlements, orders, 7)

        # 时间窗口匹配：S001(3/15)匹配O001(3/10,5天)和O002(3/18,3天)
        # S002(3/20)匹配O002(3/18,2天)
        assert len(result) == 2
        assert 'S001' in result
        assert 'S002' in result
        # O001和O002都在S001的7天窗口内
        assert len(result['S001']) == 2
        assert result['S002'][0].order_id == 'O002'

    def test_unmatched_records(self):
        """测试未匹配记录（使用批量匹配）"""
        engine = QueryEngine()

        settlements = [
            SettlementRecord(
                settle_id='S001',
                reject_code='限适应症',
                reject_reason='test',
                amount=1000.0,
                settle_date='2024-03-15'
            ),
            SettlementRecord(
                settle_id='S002',
                reject_code='限二级',
                reject_reason='test',
                amount=2000.0,
                settle_date='2024-03-20'
            ),
        ]

        orders = [
            # 超出7天窗口的医嘱
            HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                     item_code='I001', order_time='2024-03-01', dept='内科'),
        ]

        # 使用批量匹配来触发未匹配记录追踪
        result = engine.batch_match_orders(settlements, orders, 7)

        # S001和S002都没有匹配到医嘱
        unmatched = engine.get_unmatched_records()
        assert len(unmatched) == 2
        settle_ids = [r.settle_id for r in unmatched]
        assert 'S001' in settle_ids
        assert 'S002' in settle_ids

        engine.clear_unmatched_records()
        assert len(engine.get_unmatched_records()) == 0

    def test_date_parsing_edge_cases(self):
        """测试日期解析边界情况"""
        engine = QueryEngine()

        settlement = SettlementRecord(
            settle_id='S001',
            reject_code='限适应症',
            reject_reason='test',
            amount=1000.0,
            settle_date='2024-03-15'
        )

        orders = [
            HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                     item_code='I001', order_time='2024/03/10', dept='内科'),
            HisOrder(order_id='O002', patient_id='P001', diagnosis_code='D001',
                     item_code='I002', order_time='2024-03-12 10:30:00', dept='内科'),
            HisOrder(order_id='O003', patient_id='P001', diagnosis_code='D001',
                     item_code='I003', order_time='invalid-date', dept='内科'),
        ]

        matched = engine.match_orders_by_time_window(settlement, orders, 7)

        # O001 和 O002 应该匹配（有效日期格式）
        assert len(matched) == 2


class TestConvenienceFunctions:
    """便捷函数测试"""

    def test_match_orders_by_time_window_function(self):
        """测试便捷函数 match_orders_by_time_window"""
        settlement = SettlementRecord(
            settle_id='S001',
            reject_code='限适应症',
            reject_reason='test',
            amount=1000.0,
            settle_date='2024-03-15'
        )

        orders = [
            HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                     item_code='I001', order_time='2024-03-10', dept='内科'),
        ]

        matched = match_orders_by_time_window(settlement, orders, 7)
        assert len(matched) == 1
        assert matched[0].order_id == 'O001'

    def test_match_diagnoses_by_time_window_function(self):
        """测试便捷函数 match_diagnoses_by_time_window"""
        settlement = SettlementRecord(
            settle_id='S001',
            reject_code='限适应症',
            reject_reason='test',
            amount=1000.0,
            settle_date='2024-03-15'
        )

        diagnoses = [
            EmrDiagnosis(emr_id='E001', patient_id='P001', diagnosis_code='D001',
                         diagnosis_time='2024-03-10', diagnosis_type='主诊'),
        ]

        matched = match_diagnoses_by_time_window(settlement, diagnoses, 30)
        assert len(matched) == 1
        assert matched[0].emr_id == 'E001'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])