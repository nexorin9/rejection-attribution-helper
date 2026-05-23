"""
测试归因结果后处理与校验模块
"""
import pytest
from src.models import AttributionResult
from src.attribution_engine.result_processor import (
    normalize_attribution_note,
    truncate_note,
    validate_attribution_result,
    generate_human_review_prompt,
    assess_confidence,
)


class TestNormalizeAttributionNote:
    def test_normalize_removes_hallucination_words(self):
        """测试去除幻觉表述"""
        note = "根据我们的分析，我们认为该拒付是因为检查项目超限。"
        result = normalize_attribution_note(note)
        assert "根据我们的分析" not in result
        assert "我们认为" not in result

    def test_normalize_preserves_factual_content(self):
        """测试保留事实性内容"""
        note = "限二级以上医疗机构使用，药品适应症不符"
        result = normalize_attribution_note(note)
        assert "限二级以上医疗机构使用" in result
        assert "药品适应症不符" in result

    def test_normalize_handles_empty(self):
        """测试空字符串处理"""
        result = normalize_attribution_note("")
        assert result == ""

    def test_normalize_removes_extra_spaces(self):
        """测试去除多余空格"""
        note = "检查  项目   超限  使用"
        result = normalize_attribution_note(note)
        assert "  " not in result


class TestTruncateNote:
    def test_truncate_short_note_unchanged(self):
        """测试短说明保持不变"""
        note = "这是短说明"
        result = truncate_note(note, max_chars=100)
        assert result == note

    def test_truncate_long_note_at_word_boundary(self):
        """测试在单词边界截断"""
        note = "这是一个很长的归因说明需要被截断以避免文档溢出问题发生"
        result = truncate_note(note, max_chars=15)
        assert len(result) <= 18  # 15 + "..."
        assert result.endswith("...")

    def test_truncate_respects_max_chars(self):
        """测试不超过最大字符数"""
        note = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        result = truncate_note(note, max_chars=10)
        assert len(result) <= 13  # 10 + "..."


class TestValidateAttributionResult:
    def test_validate_valid_result(self):
        """测试有效归因结果"""
        result = AttributionResult(
            reject_code="RC001",
            related_orders=["O001", "O002"],
            related_diagnoses=["D001"],
            attribution_note="检查项目超限使用",
            confidence=0.8
        )
        assert validate_attribution_result(result) is True

    def test_validate_missing_reject_code(self):
        """测试缺少拒付代码"""
        result = AttributionResult(
            reject_code="",
            attribution_note="检查项目超限使用"
        )
        assert validate_attribution_result(result) is False

    def test_validate_empty_note(self):
        """测试空归因说明"""
        result = AttributionResult(
            reject_code="RC001",
            attribution_note="   "
        )
        assert validate_attribution_result(result) is False

    def test_validate_confidence_out_of_range(self):
        """测试置信度超范围"""
        result = AttributionResult(
            reject_code="RC001",
            attribution_note="检查项目超限使用",
            confidence=1.5
        )
        assert validate_attribution_result(result) is False


class TestGenerateHumanReviewPrompt:
    def test_generate_review_prompt(self):
        """测试生成人工复核提示"""
        result = AttributionResult(
            reject_code="RC001",
            related_orders=["O001", "O002"],
            related_diagnoses=["D001"],
            attribution_note="检查项目超限使用",
            confidence=0.6
        )
        prompt = generate_human_review_prompt(result)
        assert "RC001" in prompt
        assert "2" in prompt  # 关联医嘱数
        assert "1" in prompt  # 关联诊断数
        assert "检查项目超限使用" in prompt

    def test_generate_review_prompt_without_confidence(self):
        """测试无置信度时提示"""
        result = AttributionResult(
            reject_code="RC001",
            attribution_note="检查项目超限使用"
        )
        prompt = generate_human_review_prompt(result)
        assert "置信度" not in prompt


class TestAssessConfidence:
    def test_confidence_with_related_orders(self):
        """测试有关联医嘱时置信度"""
        result = AttributionResult(
            reject_code="RC001",
            related_orders=["O001"],
            attribution_note="检查项目超限使用"
        )
        score = assess_confidence(result)
        assert score > 0.5

    def test_confidence_with_related_diagnoses(self):
        """测试有关联诊断时置信度"""
        result = AttributionResult(
            reject_code="RC001",
            related_diagnoses=["D001"],
            attribution_note="检查项目超限使用"
        )
        score = assess_confidence(result)
        assert score > 0.5

    def test_confidence_with_policy_keywords(self):
        """测试包含政策条款关键词"""
        result = AttributionResult(
            reject_code="RC001",
            related_orders=["O001"],
            attribution_note="限二级以上医疗机构使用该药品，适应症不符医保报销规定。该项目超医保限制使用，违反医保政策相关条款"
        )
        score = assess_confidence(result)
        assert score >= 0.7

    def test_confidence_normalized_to_0_1(self):
        """测试置信度在 0-1 范围内"""
        result = AttributionResult(
            reject_code="RC001",
            related_orders=["O001"],
            related_diagnoses=["D001"],
            attribution_note="限适应症使用"
        )
        score = assess_confidence(result)
        assert 0.0 <= score <= 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])