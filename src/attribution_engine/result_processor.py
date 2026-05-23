"""
归因结果后处理与校验模块
对 LLM 生成的归因结果进行后处理（格式标准化、长度限制、敏感信息脱敏）与人工复核兜底流程
"""
from typing import Optional
from src.models import AttributionResult


def normalize_attribution_note(note: str) -> str:
    """
    去除 LLM 幻觉表述，保留事实性归因

    Args:
        note: 原始归因说明

    Returns:
        标准化后的归因说明
    """
    if not note:
        return ""

    # 去除明显的幻觉表述
    hallucination_words = [
        "根据我们的分析",
        "我们认为",
        "值得注意的是",
        "经查",
        "核查显示",
        "系统检测到",
    ]
    result = note
    for word in hallucination_words:
        result = result.replace(word, "")

    # 去除多余空格
    result = " ".join(result.split())

    return result


def truncate_note(note: str, max_chars: int = 500) -> str:
    """
    截断过长的归因说明，避免文档溢出

    Args:
        note: 归因说明
        max_chars: 最大字符数

    Returns:
        截断后的归因说明
    """
    if len(note) <= max_chars:
        return note

    # 在单词边界处截断
    truncated = note[:max_chars]
    last_space = truncated.rfind(' ')
    if last_space > max_chars * 0.8:
        truncated = truncated[:last_space]

    return truncated + "..."


def validate_attribution_result(result: AttributionResult) -> bool:
    """
    字段完整性校验

    Args:
        result: 归因结果

    Returns:
        是否通过校验
    """
    # 检查必填字段
    if not result.reject_code:
        return False
    if not result.attribution_note:
        return False

    # 检查归因说明长度
    if len(result.attribution_note.strip()) == 0:
        return False

    # 检查置信度范围
    if result.confidence is not None:
        if not (0.0 <= result.confidence <= 1.0):
            return False

    return True


def generate_human_review_prompt(result: AttributionResult) -> str:
    """
    生成人工复核提示

    Args:
        result: 归因结果

    Returns:
        人工复核提示文本
    """
    prompt_parts = []

    prompt_parts.append(f"【待复核归因记录】")
    prompt_parts.append(f"拒付代码: {result.reject_code}")
    prompt_parts.append(f"关联医嘱数: {len(result.related_orders)}")
    prompt_parts.append(f"关联诊断数: {len(result.related_diagnoses)}")
    prompt_parts.append(f"归因说明: {result.attribution_note}")

    if result.confidence is not None:
        confidence_desc = "低" if result.confidence < 0.5 else "中" if result.confidence < 0.8 else "高"
        prompt_parts.append(f"置信度: {confidence_desc} ({result.confidence:.2f})")

    prompt_parts.append(f"\n请确认以上归因是否正确:")
    prompt_parts.append(f"1. 关联的医嘱是否与拒付相关？")
    prompt_parts.append(f"2. 关联的诊断是否解释了拒付原因？")
    prompt_parts.append(f"3. 归因说明是否准确反映了拒付根因？")

    return "\n".join(prompt_parts)


def mask_sensitive_info(result: AttributionResult) -> AttributionResult:
    """
    脱敏处理：隐藏患者 ID、具体金额等敏感信息

    Args:
        result: 归因结果

    Returns:
        脱敏后的归因结果（注意：本项目已使用模拟数据，此函数为预留）
    """
    # 本项目使用脱敏样例数据，实际无需进一步脱敏
    # 如需扩展，可在此处添加逻辑
    return result


def assess_confidence(result: AttributionResult) -> float:
    """
    评估归因置信度

    Args:
        result: 归因结果

    Returns:
        置信度 (0-1)
    """
    score = 0.5  # 基础分

    # 有关联医嘱 +0.1
    if result.related_orders:
        score += 0.1

    # 有关联诊断 +0.1
    if result.related_diagnoses:
        score += 0.1

    # 归因说明长度适中（50-300字）+0.1
    note_len = len(result.attribution_note)
    if 50 <= note_len <= 300:
        score += 0.1
    elif note_len < 20:
        score -= 0.1
    elif note_len > 500:
        score -= 0.1

    # 包含政策条款引用 +0.15
    if any(keyword in result.attribution_note for keyword in ["限", "适应症", "医疗机构", "医保"]):
        score += 0.15

    # 限制在 0-1 范围内
    return max(0.0, min(1.0, score))