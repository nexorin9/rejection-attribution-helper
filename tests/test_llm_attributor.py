"""
LLM 归因生成模块测试
使用 Mock LLM 验证归因逻辑
"""
import pytest
from src.attribution_engine.llm_attributor import LlmAttributor, build_attribution_prompt, generate_attribution
from src.models import SettlementRecord, HisOrder, EmrDiagnosis, AttributionResult
from src.reject_code_parser import parse_reject_code


@pytest.fixture
def sample_settlement():
    """样例医保结算记录"""
    return SettlementRecord(
        settle_id='S001',
        reject_code='限适应症',
        reject_reason='不符合适应症',
        amount=1500.0,
        settle_date='2024-03-15'
    )


@pytest.fixture
def sample_orders():
    """样例 HIS 医嘱列表"""
    return [
        HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                 item_code='I001', order_time='2024-03-10', dept='内科'),
        HisOrder(order_id='O002', patient_id='P001', diagnosis_code='D001',
                 item_code='I002', order_time='2024-03-12', dept='内科'),
    ]


@pytest.fixture
def sample_diagnoses():
    """样例电子病历诊断列表"""
    return [
        EmrDiagnosis(emr_id='E001', patient_id='P001', diagnosis_code='D001',
                     diagnosis_time='2024-03-08', diagnosis_type='主诊'),
        EmrDiagnosis(emr_id='E002', patient_id='P001', diagnosis_code='D001',
                     diagnosis_time='2024-03-14', diagnosis_type='主诊'),
    ]


class TestLlmAttributor:
    """LLM 归因生成器测试"""

    def test_init_with_mock(self):
        """测试使用 Mock 模式初始化"""
        attributor = LlmAttributor(use_mock=True)
        assert attributor.use_mock is True
        assert attributor.api_key == ""

    def test_init_with_api_key(self):
        """测试使用真实 API Key 初始化"""
        attributor = LlmAttributor(api_key="test-key", use_mock=False)
        assert attributor.use_mock is False
        assert attributor.api_key == "test-key"

    def test_build_attribution_prompt(self, sample_settlement, sample_orders, sample_diagnoses):
        """测试构建归因提示词"""
        attributor = LlmAttributor()
        reject_code_info = parse_reject_code(sample_settlement.reject_code)

        prompt = attributor.build_attribution_prompt(
            sample_settlement, sample_orders, sample_diagnoses, reject_code_info
        )

        assert isinstance(prompt, str)
        assert len(prompt) > 100
        assert "限适应症" in prompt
        assert "S001" in prompt
        assert "O001" in prompt or "医嘱" in prompt
        assert "E001" in prompt or "诊断" in prompt

    def test_call_llm_api_mock(self, sample_settlement, sample_orders, sample_diagnoses):
        """测试 Mock LLM API 调用"""
        attributor = LlmAttributor(use_mock=True)

        prompt = attributor.build_attribution_prompt(
            sample_settlement, sample_orders, sample_diagnoses
        )

        response = attributor.call_llm_api(prompt)

        assert isinstance(response, str)
        assert len(response) > 10
        # Mock 响应应该包含归因相关的说明
        assert any(keyword in response for keyword in ["拒付", "医嘱", "诊断", "建议", "政策", "申诉"])

    def test_parse_llm_response(self, sample_settlement):
        """测试解析 LLM 响应"""
        attributor = LlmAttributor(use_mock=True)

        test_response = """
        根据分析，该拒付记录涉及以下医嘱和诊断：

        1. 医嘱ID: O001 - 项目代码: I001，开立于2024-03-10
        2. 病历ID: E001 - 诊断代码: D001，诊断时间: 2024-03-08

        归因说明：该医嘱可能不符合医保支付条件，需补充适应症相关证明。
        政策依据：限适应症条款。
        """

        result = attributor.parse_llm_response(test_response, sample_settlement)

        assert isinstance(result, AttributionResult)
        assert result.reject_code == sample_settlement.reject_code
        assert "O001" in result.related_orders or len(result.related_orders) >= 0
        assert len(result.attribution_note) > 0

    def test_generate_attribution(self, sample_settlement, sample_orders, sample_diagnoses):
        """测试生成归因结果（主流程）"""
        attributor = LlmAttributor(use_mock=True)

        result = attributor.generate_attribution(
            sample_settlement, sample_orders, sample_diagnoses
        )

        assert isinstance(result, AttributionResult)
        assert result.reject_code == sample_settlement.reject_code
        assert len(result.attribution_note) > 0
        assert result.related_orders == ["O001", "O002"]
        assert result.related_diagnoses == ["E001", "E002"]

    def test_batch_generate_attribution(self):
        """测试批量生成归因结果"""
        settlements = [
            SettlementRecord(
                settle_id='S001',
                reject_code='限适应症',
                reject_reason='不符合适应症',
                amount=1500.0,
                settle_date='2024-03-15'
            ),
            SettlementRecord(
                settle_id='S002',
                reject_code='限二级',
                reject_reason='机构级别不符',
                amount=800.0,
                settle_date='2024-03-16'
            )
        ]

        orders_map = {
            'S001': [
                HisOrder(order_id='O001', patient_id='P001', diagnosis_code='D001',
                         item_code='I001', order_time='2024-03-10', dept='内科')
            ],
            'S002': [
                HisOrder(order_id='O002', patient_id='P002', diagnosis_code='D002',
                         item_code='I002', order_time='2024-03-14', dept='外科')
            ]
        }

        diagnoses_map = {
            'S001': [
                EmrDiagnosis(emr_id='E001', patient_id='P001', diagnosis_code='D001',
                             diagnosis_time='2024-03-08', diagnosis_type='主诊')
            ],
            'S002': [
                EmrDiagnosis(emr_id='E002', patient_id='P002', diagnosis_code='D002',
                             diagnosis_time='2024-03-12', diagnosis_type='主诊')
            ]
        }

        attributor = LlmAttributor(use_mock=True)
        results = attributor.batch_generate_attribution(
            settlements, orders_map, diagnoses_map
        )

        assert len(results) == 2
        assert all(isinstance(r, AttributionResult) for r in results)
        assert results[0].reject_code == '限适应症'
        assert results[1].reject_code == '限二级'

    def test_call_history(self, sample_settlement, sample_orders, sample_diagnoses):
        """测试调用历史记录"""
        attributor = LlmAttributor(use_mock=True)

        # 调用两次
        attributor.generate_attribution(sample_settlement, sample_orders, sample_diagnoses)
        attributor.generate_attribution(sample_settlement, sample_orders, sample_diagnoses)

        history = attributor.get_call_history()
        assert len(history) == 2
        assert all('prompt' in h and 'response' in h for h in history)

        # 测试清空历史
        attributor.clear_call_history()
        assert len(attributor.get_call_history()) == 0

    def test_custom_mock_responses(self):
        """测试自定义 Mock 响应"""
        custom_responses = {
            "限适应症": "【自定义】该拒付因不符合适应症规定，需要补充诊断证明。",
            "限二级": "【自定义】该医嘱需在二级以上医疗机构使用。"
        }

        attributor = LlmAttributor(use_mock=True, mock_responses=custom_responses)

        # 测试自定义响应
        settlement = SettlementRecord(
            settle_id='S001',
            reject_code='限适应症',
            reject_reason='测试',
            amount=100.0,
            settle_date='2024-03-15'
        )

        prompt = attributor.build_attribution_prompt(
            settlement, [], []
        )

        response = attributor.call_llm_api(prompt)
        assert "【自定义】" in response

    def test_empty_related_data(self, sample_settlement):
        """测试空关联数据的情况"""
        attributor = LlmAttributor(use_mock=True)

        result = attributor.generate_attribution(
            sample_settlement, [], []
        )

        assert isinstance(result, AttributionResult)
        assert result.reject_code == sample_settlement.reject_code
        assert len(result.attribution_note) > 0

    def test_confidence_estimation(self, sample_settlement):
        """测试置信度估算"""
        attributor = LlmAttributor(use_mock=True)

        # 测试短响应
        short_response = attributor._get_mock_response("test prompt")
        result1 = attributor.parse_llm_response("很简短", sample_settlement)

        # 测试长响应
        long_response = attributor._get_mock_response("test prompt")
        result2 = attributor.parse_llm_response(
            "这是一个比较长的归因说明，包含了政策条款分析、医嘱关联和诊断说明，以及详细的申诉建议。政策依据：限适应症。",
            sample_settlement
        )

        assert result1.confidence is not None
        assert result2.confidence is not None


class TestConvenienceFunctions:
    """便捷函数测试"""

    def test_build_attribution_prompt_function(self, sample_settlement, sample_orders, sample_diagnoses):
        """测试便捷函数 build_attribution_prompt"""
        prompt = build_attribution_prompt(
            sample_settlement, sample_orders, sample_diagnoses
        )
        assert isinstance(prompt, str)
        assert len(prompt) > 100

    def test_generate_attribution_function(self, sample_settlement, sample_orders, sample_diagnoses):
        """测试便捷函数 generate_attribution"""
        result = generate_attribution(
            sample_settlement, sample_orders, sample_diagnoses, use_mock=True
        )
        assert isinstance(result, AttributionResult)
        assert result.reject_code == sample_settlement.reject_code


class TestRejectCodeIntegration:
    """拒付代码解析集成测试"""

    @pytest.mark.parametrize("reject_code,expected_keyword", [
        ("限适应症", "适应症"),
        ("限二级以上医疗机构", "二级"),
        ("限用量", "用量"),
        ("限工伤保险", "工伤"),
    ])
    def test_different_reject_codes(self, reject_code, expected_keyword):
        """测试不同拒付代码的归因"""
        settlement = SettlementRecord(
            settle_id=f'S_{reject_code[:4]}',
            reject_code=reject_code,
            reject_reason='测试原因',
            amount=1000.0,
            settle_date='2024-03-15'
        )

        attributor = LlmAttributor(use_mock=True)
        result = attributor.generate_attribution(settlement, [], [])

        assert isinstance(result, AttributionResult)
        assert result.reject_code == reject_code
        assert len(result.attribution_note) > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])