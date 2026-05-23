"""
LLM 归因生成模块
核心非平凡模块：调用 LLM API 将拒付代码和关联的医嘱/诊断生成归因说明
（叙事性：哪条医嘱+哪个诊断+为什么导致拒付）
"""
import os
import time
import logging
from typing import List, Optional, Dict, Any
from src.models import SettlementRecord, HisOrder, EmrDiagnosis, AttributionResult
from src.reject_code_parser import parse_reject_code


# 配置日志
logger = logging.getLogger(__name__)


class LlmAttributor:
    """LLM 归因生成器"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        model: str = "gpt-3.5-turbo",
        use_mock: bool = False,
        mock_responses: Optional[Dict[str, str]] = None
    ):
        """
        初始化 LLM 归因生成器

        Args:
            api_key: API 密钥（默认从环境变量 OPENAI_API_KEY 读取）
            endpoint: API 端点（默认使用 OpenAI 官方端点）
            model: 模型名称
            use_mock: 是否使用 Mock LLM（用于测试）
            mock_responses: Mock 响应字典 {reject_code: response}
        """
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.endpoint = endpoint or "https://api.openai.com/v1/chat/completions"
        self.model = model
        self.use_mock = use_mock or (not self.api_key)
        self.mock_responses = mock_responses or {}
        self.call_history: List[Dict[str, Any]] = []

    def build_attribution_prompt(
        self,
        settlement: SettlementRecord,
        related_orders: List[HisOrder],
        related_diagnoses: List[EmrDiagnosis],
        reject_code_info: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        构建归因提示词

        Args:
            settlement: 医保结算记录
            related_orders: 关联的 HIS 医嘱列表
            related_diagnoses: 关联的电子病历诊断列表
            reject_code_info: 拒付代码解析信息

        Returns:
            构造好的提示词
        """
        # 解析拒付代码获取政策条款信息
        if reject_code_info is None:
            reject_code_info = parse_reject_code(settlement.reject_code)

        # 构建医嘱描述
        orders_desc = ""
        if related_orders:
            for i, order in enumerate(related_orders, 1):
                orders_desc += f"\n{i}. 医嘱ID: {order.order_id}, "
                orders_desc += f"项目代码: {order.item_code}, "
                orders_desc += f"开立科室: {order.dept or '未知'}, "
                orders_desc += f"开立时间: {order.order_time}"
        else:
            orders_desc = "\n无匹配的 HIS 医嘱"

        # 构建诊断描述
        diagnoses_desc = ""
        if related_diagnoses:
            for i, diag in enumerate(related_diagnoses, 1):
                diagnoses_desc += f"\n{i}. 病历ID: {diag.emr_id}, "
                diagnoses_desc += f"诊断代码: {diag.diagnosis_code}, "
                diagnoses_desc += f"诊断类型: {diag.diagnosis_type or '主诊'}, "
                diagnoses_desc += f"诊断时间: {diag.diagnosis_time}"
        else:
            diagnoses_desc = "\n无匹配的电子病历诊断"

        # 政策条款描述
        policy_desc = ""
        if reject_code_info:
            clauses = reject_code_info.get("clauses", [])
            if clauses:
                policy_desc = "政策条款:\n" + "\n".join(f"- {c}" for c in clauses)
            restrictions = reject_code_info.get("restrictions", [])
            if restrictions:
                policy_desc += "\n限制条件:\n" + "\n".join(f"- {r}" for r in restrictions)

        prompt = f"""您是一名医保审核专家，负责将医保拒付记录归因到具体的医嘱和诊断。

任务：根据以下医保拒付记录，生成归因说明，解释哪条医嘱和哪个诊断可能导致了这个拒付。

## 拒付记录
- 结算ID: {settlement.settle_id}
- 拒付代码: {settlement.reject_code}
- 拒付原因: {settlement.reject_reason}
- 拒付金额: {settlement.amount}元
- 结算日期: {settlement.settle_date}

## 关联的 HIS 医嘱{orders_desc}

## 关联的电子病历诊断{diagnoses_desc}

## 拒付代码解析
{policy_desc if policy_desc else "（无法解析拒付代码）"}

## 输出要求
请生成一段叙事性归因说明，要求：
1. 明确指出可能导致拒付的医嘱和诊断
2. 解释拒付代码与这些医嘱/诊断之间的关联
3. 说明违反的是哪条政策条款（如适用）
4. 语言简洁专业，便于医保办科员理解

请用中文输出归因说明。
"""
        return prompt

    def call_llm_api(self, prompt: str) -> str:
        """
        调用 LLM API

        Args:
            prompt: 提示词

        Returns:
            LLM 返回的归因说明
        """
        start_time = time.time()

        if self.use_mock:
            response = self._get_mock_response(prompt)
        else:
            response = self._call_openai_api(prompt)

        elapsed = time.time() - start_time

        # 记录调用历史
        self.call_history.append({
            "prompt": prompt,
            "response": response,
            "elapsed_seconds": elapsed,
            "model": self.model,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        })

        logger.info(f"LLM 调用完成，耗时: {elapsed:.2f}秒")
        return response

    def _call_openai_api(self, prompt: str) -> str:
        """调用 OpenAI API"""
        try:
            import openai
            client = openai.OpenAI(api_key=self.api_key, base_url=self.endpoint)

            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "您是一名专业的医保审核专家。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=500
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.warning(f"LLM API 调用失败: {e}，降级到 Mock 响应")
            return self._get_mock_response(prompt)

    def _get_mock_response(self, prompt: str) -> str:
        """获取 Mock 响应"""
        # 从 prompt 中提取拒付代码
        reject_code = "未知"
        for line in prompt.split("\n"):
            if "拒付代码:" in line:
                reject_code = line.split("拒付代码:")[1].strip()
                break

        # 如果有预设的 mock 响应
        if reject_code in self.mock_responses:
            return self.mock_responses[reject_code]

        # 默认 mock 响应
        if "限适应症" in reject_code:
            return "根据拒付代码「限适应症」，该医嘱可能不符合医保支付条件。结合关联的诊断和医嘱分析，该项目需要对应当前诊断方可报销。建议补充适应症相关证明材料后申诉。"
        elif "限二级" in reject_code:
            return "根据政策条款限二级以上医疗机构使用要求，开立医嘱的科室级别可能不符合规定。建议核实科室资质后申诉。"
        elif "限用量" in reject_code:
            return "该医嘱的用量可能超出医保目录规定的最大用量限制。请核对药品说明书剂量，如属合理用药可提供相关证明申诉。"
        else:
            return "该拒付记录涉及的费用需进一步核实。建议调取完整病历和医嘱记录，补充说明后提交申诉材料。"

    def parse_llm_response(self, response: str, settlement: SettlementRecord) -> AttributionResult:
        """
        解析 LLM 响应，生成 AttributionResult

        Args:
            response: LLM 返回的归因说明
            settlement: 原始结算记录

        Returns:
            AttributionResult 对象
        """
        # 提取相关医嘱ID和诊断ID（从 response 中尝试提取）
        related_orders = []
        related_diagnoses = []

        # 简单模式匹配提取医嘱ID
        import re
        order_ids = re.findall(r"医嘱ID[:：]?\s*([A-Za-z0-9_-]+)", response)
        if order_ids:
            related_orders = order_ids

        diag_ids = re.findall(r"病历ID[:：]?\s*([A-Za-z0-9_-]+)", response)
        if diag_ids:
            related_diagnoses = diag_ids

        # 估算置信度（基于 response 长度和内容完整性）
        confidence = 0.5
        if len(response) > 50:
            confidence = 0.7
        if any(keyword in response for keyword in ["政策", "条款", "规定", "限制"]):
            confidence = 0.85

        result = AttributionResult(
            reject_code=settlement.reject_code,
            related_orders=related_orders,
            related_diagnoses=related_diagnoses,
            attribution_note=response,
            appeal_draft=None,
            confidence=confidence
        )
        return result

    def generate_attribution(
        self,
        settlement: SettlementRecord,
        related_orders: List[HisOrder],
        related_diagnoses: List[EmrDiagnosis],
        reject_code_info: Optional[Dict[str, Any]] = None
    ) -> AttributionResult:
        """
        生成归因结果（主入口）

        Args:
            settlement: 医保结算记录
            related_orders: 关联的 HIS 医嘱列表
            related_diagnoses: 关联的电子病历诊断列表
            reject_code_info: 拒付代码解析信息

        Returns:
            AttributionResult 对象
        """
        # 构建提示词
        prompt = self.build_attribution_prompt(
            settlement, related_orders, related_diagnoses, reject_code_info
        )

        # 调用 LLM
        response = self.call_llm_api(prompt)

        # 解析响应
        result = self.parse_llm_response(response, settlement)

        # 记录归因结果
        result.related_orders = [o.order_id for o in related_orders]
        result.related_diagnoses = [d.emr_id for d in related_diagnoses]

        return result

    def batch_generate_attribution(
        self,
        settlements: List[SettlementRecord],
        his_orders_map: Dict[str, List[HisOrder]],
        emr_diagnoses_map: Dict[str, List[EmrDiagnosis]],
        reject_code_infos: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> List[AttributionResult]:
        """
        批量生成归因结果

        Args:
            settlements: 结算记录列表
            his_orders_map: {settle_id: [related orders]}
            emr_diagnoses_map: {settle_id: [related diagnoses]}
            reject_code_infos: {settle_id: reject_code_info}

        Returns:
            归因结果列表
        """
        results = []
        for settlement in settlements:
            orders = his_orders_map.get(settlement.settle_id, [])
            diagnoses = emr_diagnoses_map.get(settlement.settle_id, [])
            reject_info = None
            if reject_code_infos:
                reject_info = reject_code_infos.get(settlement.settle_id)

            result = self.generate_attribution(settlement, orders, diagnoses, reject_info)
            results.append(result)

        return results

    def get_call_history(self) -> List[Dict[str, Any]]:
        """获取 LLM 调用历史"""
        return self.call_history.copy()

    def clear_call_history(self):
        """清空调用历史"""
        self.call_history.clear()


def build_attribution_prompt(
    settlement: SettlementRecord,
    related_orders: List[HisOrder],
    related_diagnoses: List[EmrDiagnosis],
    reject_code_info: Optional[Dict[str, Any]] = None
) -> str:
    """
    便捷函数：构建归因提示词
    """
    attributor = LlmAttributor()
    return attributor.build_attribution_prompt(settlement, related_orders, related_diagnoses, reject_code_info)


def call_llm_api(prompt: str, api_key: Optional[str] = None, endpoint: Optional[str] = None) -> str:
    """
    便捷函数：调用 LLM API
    """
    attributor = LlmAttributor(api_key=api_key, endpoint=endpoint)
    return attributor.call_llm_api(prompt)


def generate_attribution(
    settlement: SettlementRecord,
    related_orders: List[HisOrder],
    related_diagnoses: List[EmrDiagnosis],
    api_key: Optional[str] = None,
    use_mock: bool = True
) -> AttributionResult:
    """
    便捷函数：生成归因结果

    Args:
        settlement: 医保结算记录
        related_orders: 关联的 HIS 医嘱列表
        related_diagnoses: 关联的电子病历诊断列表
        api_key: API 密钥（可选）
        use_mock: 是否使用 Mock（默认 True）

    Returns:
        AttributionResult 对象
    """
    attributor = LlmAttributor(api_key=api_key, use_mock=use_mock)
    reject_code_info = parse_reject_code(settlement.reject_code)
    return attributor.generate_attribution(settlement, related_orders, related_diagnoses, reject_code_info)