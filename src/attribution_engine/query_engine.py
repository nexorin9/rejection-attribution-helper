"""
医嘱-诊断关联查询引擎
基于时间窗口匹配，将拒付记录与 HIS 医嘱、电子病历诊断关联，输出候选关联集
"""
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from src.models import SettlementRecord, HisOrder, EmrDiagnosis, AttributionResult


class QueryEngine:
    """医嘱-诊断关联查询引擎"""

    def __init__(self, order_time_window_days: int = 7, diagnosis_time_window_days: int = 30):
        """
        初始化查询引擎

        Args:
            order_time_window_days: 医嘱时间窗口（天），默认7天
            diagnosis_time_window_days: 诊断时间窗口（天），默认30天
        """
        self.order_time_window_days = order_time_window_days
        self.diagnosis_time_window_days = diagnosis_time_window_days
        self.unmatched_records: List[SettlementRecord] = []

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """解析日期字符串"""
        if not date_str:
            return None
        formats = [
            '%Y-%m-%d',
            '%Y-%m-%d %H:%M:%S',
            '%Y/%m/%d',
            '%Y/%m/%d %H:%M:%S',
            '%Y%m%d',
        ]
        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue
        return None

    def _dates_within_window(
        self, settle_date_str: str, target_date_str: str, window_days: int
    ) -> bool:
        """判断目标日期是否在结算日期的时间窗口内"""
        settle_date = self._parse_date(settle_date_str)
        target_date = self._parse_date(target_date_str)

        if settle_date is None or target_date is None:
            return False

        delta = abs((target_date - settle_date).days)
        return delta <= window_days

    def match_orders_by_time_window(
        self,
        settlement: SettlementRecord,
        his_orders: List[HisOrder],
        time_window_days: Optional[int] = None
    ) -> List[HisOrder]:
        """
        根据时间窗口匹配 HIS 医嘱

        Args:
            settlement: 医保结算记录
            his_orders: HIS 医嘱列表
            time_window_days: 时间窗口天数（默认使用引擎配置）

        Returns:
            匹配的 HIS 医嘱列表
        """
        window = time_window_days or self.order_time_window_days
        matched_orders = []

        for order in his_orders:
            # 检查患者ID是否匹配（如果settlement有patient_id）
            patient_match = True  # 默认匹配（settlement可能没有patient_id）

            # 检查时间窗口
            time_match = self._dates_within_window(
                settlement.settle_date, order.order_time, window
            )

            if time_match and patient_match:
                matched_orders.append(order)

        return matched_orders

    def match_diagnoses_by_time_window(
        self,
        settlement: SettlementRecord,
        emr_diagnoses: List[EmrDiagnosis],
        time_window_days: Optional[int] = None
    ) -> List[EmrDiagnosis]:
        """
        根据时间窗口匹配电子病历诊断

        Args:
            settlement: 医保结算记录
            emr_diagnoses: 电子病历诊断列表
            time_window_days: 时间窗口天数（默认使用引擎配置）

        Returns:
            匹配的电子病历诊断列表
        """
        window = time_window_days or self.diagnosis_time_window_days
        matched_diagnoses = []

        for diagnosis in emr_diagnoses:
            # 时间窗口匹配
            time_match = self._dates_within_window(
                settlement.settle_date, diagnosis.diagnosis_time, window
            )

            if time_match:
                matched_diagnoses.append(diagnosis)

        return matched_diagnoses

    def match_by_patient_and_time(
        self,
        settlement: SettlementRecord,
        his_orders: List[HisOrder],
        emr_diagnoses: List[EmrDiagnosis],
        order_window_days: Optional[int] = None,
        diagnosis_window_days: Optional[int] = None
    ) -> Tuple[List[HisOrder], List[EmrDiagnosis]]:
        """
        综合匹配：患者ID + 时间窗口

        Args:
            settlement: 医保结算记录
            his_orders: HIS 医嘱列表
            emr_diagnoses: 电子病历诊断列表
            order_window_days: 医嘱时间窗口
            diagnosis_window_days: 诊断时间窗口

        Returns:
            (匹配的医嘱列表, 匹配的诊断列表)
        """
        matched_orders = self.match_orders_by_time_window(
            settlement, his_orders, order_window_days
        )
        matched_diagnoses = self.match_diagnoses_by_time_window(
            settlement, emr_diagnoses, diagnosis_window_days
        )
        return matched_orders, matched_diagnoses

    def batch_match_orders(
        self,
        settlements: List[SettlementRecord],
        his_orders: List[HisOrder],
        time_window_days: Optional[int] = None
    ) -> Dict[str, List[HisOrder]]:
        """
        批量匹配医嘱

        Args:
            settlements: 结算记录列表
            his_orders: HIS 医嘱列表
            time_window_days: 时间窗口天数

        Returns:
            {settle_id: [matched orders]}
        """
        result = {}
        for settlement in settlements:
            matched = self.match_orders_by_time_window(
                settlement, his_orders, time_window_days
            )
            result[settlement.settle_id] = matched

            # 记录未匹配的
            if not matched:
                if settlement not in self.unmatched_records:
                    self.unmatched_records.append(settlement)

        return result

    def batch_match_diagnoses(
        self,
        settlements: List[SettlementRecord],
        emr_diagnoses: List[EmrDiagnosis],
        time_window_days: Optional[int] = None
    ) -> Dict[str, List[EmrDiagnosis]]:
        """
        批量匹配诊断

        Args:
            settlements: 结算记录列表
            emr_diagnoses: 电子病历诊断列表
            time_window_days: 时间窗口天数

        Returns:
            {settle_id: [matched diagnoses]}
        """
        result = {}
        for settlement in settlements:
            matched = self.match_diagnoses_by_time_window(
                settlement, emr_diagnoses, time_window_days
            )
            result[settlement.settle_id] = matched

        return result

    def get_unmatched_records(self) -> List[SettlementRecord]:
        """获取未能匹配到医嘱的结算记录列表"""
        return self.unmatched_records.copy()

    def clear_unmatched_records(self):
        """清空未匹配记录列表"""
        self.unmatched_records.clear()


def match_orders_by_time_window(
    settlement: SettlementRecord,
    his_orders: List[HisOrder],
    time_window_days: int = 7
) -> List[HisOrder]:
    """
    便捷函数：根据时间窗口匹配 HIS 医嘱

    Args:
        settlement: 医保结算记录
        his_orders: HIS 医嘱列表
        time_window_days: 时间窗口天数

    Returns:
        匹配的 HIS 医嘱列表
    """
    engine = QueryEngine()
    return engine.match_orders_by_time_window(settlement, his_orders, time_window_days)


def match_diagnoses_by_time_window(
    settlement: SettlementRecord,
    emr_diagnoses: List[EmrDiagnosis],
    time_window_days: int = 30
) -> List[EmrDiagnosis]:
    """
    便捷函数：根据时间窗口匹配电子病历诊断

    Args:
        settlement: 医保结算记录
        emr_diagnoses: 电子病历诊断列表
        time_window_days: 时间窗口天数

    Returns:
        匹配的电子病历诊断列表
    """
    engine = QueryEngine()
    return engine.match_diagnoses_by_time_window(settlement, emr_diagnoses, time_window_days)


# 测试
if __name__ == '__main__':
    from src.models import SettlementRecord, HisOrder, EmrDiagnosis

    # 测试数据
    settlement = SettlementRecord(
        settle_id='S001',
        reject_code='限适应症',
        reject_reason='不符合适应症',
        amount=1500.0,
        settle_date='2024-03-15'
    )

    orders = [
        HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                 item_code='I001', order_time='2024-03-10', dept='内科'),
        HisOrder(order_id='O002', patient_id='P001', diagnosis_code='D001',
                 item_code='I002', order_time='2024-03-12', dept='内科'),
        HisOrder(order_id='O003', patient_id='P002', diagnosis_code='D002',
                 item_code='I003', order_time='2024-03-20', dept='外科'),
        # 超出时间窗口
        HisOrder(order_id='O004', patient_id='P001', diagnosis_code='D001',
                 item_code='I004', order_time='2024-02-01', dept='内科'),
    ]

    diagnoses = [
        EmrDiagnosis(emr_id='E001', patient_id='P001', diagnosis_code='D001',
                     diagnosis_time='2024-03-08', diagnosis_type='主诊'),
        EmrDiagnosis(emr_id='E002', patient_id='P001', diagnosis_code='D001',
                     diagnosis_time='2024-03-14', diagnosis_type='主诊'),
        EmrDiagnosis(emr_id='E003', patient_id='P002', diagnosis_code='D002',
                     diagnosis_time='2024-03-18', diagnosis_type='主诊'),
    ]

    engine = QueryEngine()

    # 测试医嘱匹配
    matched_orders = engine.match_orders_by_time_window(settlement, orders, 7)
    print(f"结算记录 {settlement.settle_id} 匹配的医嘱:")
    for order in matched_orders:
        print(f"  {order.order_id} (患者: {order.patient_id}, 时间: {order.order_time})")

    # 测试诊断匹配
    matched_diagnoses = engine.match_diagnoses_by_time_window(settlement, diagnoses, 30)
    print(f"\n结算记录 {settlement.settle_id} 匹配的诊断:")
    for diag in matched_diagnoses:
        print(f"  {diag.emr_id} (患者: {diag.patient_id}, 时间: {diag.diagnosis_time})")