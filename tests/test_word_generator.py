"""
Word 申诉材料生成器测试
"""
import os
import sys
import tempfile
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.models import AttributionResult
from src.appeal_draft_generator.word_generator import (
    create_appeal_document,
    _generate_appeal_reason,
    _set_cell_bold,
)


def test_create_appeal_document():
    """验证 Word 文档创建"""
    results = [
        AttributionResult(
            reject_code="E1301",
            related_orders=["ORD001", "ORD002"],
            related_diagnoses=["DIA001"],
            attribution_note="根据医保政策限制，该药品限二级以上医疗机构使用。经查，该患者为门诊患者，在一级医院就诊，不符合使用条件。",
            appeal_draft=None,
            confidence=0.75
        ),
        AttributionResult(
            reject_code="E1302",
            related_orders=["ORD003"],
            related_diagnoses=["DIA002", "DIA003"],
            attribution_note="该检查项目限适应症使用，经查患者诊断为XXX，符合医保报销条件。",
            appeal_draft=None,
            confidence=0.85
        ),
    ]

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        output_path = f.name

    try:
        create_appeal_document(results, output_path, hospital_name="测试医院")

        # 验证文件存在且非空
        assert os.path.exists(output_path), "文件不存在"
        assert os.path.getsize(output_path) > 0, "文件为空"

        # 验证文件可以被 python-docx 打开
        from docx import Document
        doc = Document(output_path)
        assert len(doc.paragraphs) > 0, "文档无内容"

        print(f"测试通过：文档已生成 {output_path}")

    finally:
        if os.path.exists(output_path):
            os.unlink(output_path)


def test_generate_appeal_reason():
    """验证申诉理由生成"""
    result_with_orders = AttributionResult(
        reject_code="E1301",
        related_orders=["ORD001", "ORD002"],
        related_diagnoses=["DIA001"],
        attribution_note="测试说明",
        confidence=0.8
    )

    reason = _generate_appeal_reason(result_with_orders)
    assert "医嘱 2 条" in reason, "应包含医嘱数量"
    assert "诊断 1 项" in reason, "应包含诊断数量"

    result_empty = AttributionResult(
        reject_code="E1302",
        related_orders=[],
        related_diagnoses=[],
        attribution_note="测试说明",
        confidence=0.5
    )

    reason_empty = _generate_appeal_reason(result_empty)
    assert "符合医保报销规定" in reason_empty, "空结果应有默认申诉理由"

    print("测试通过：申诉理由生成正确")


def test_document_structure():
    """验证文档结构完整性"""
    results = [
        AttributionResult(
            reject_code="E1301",
            related_orders=["ORD001"],
            related_diagnoses=["DIA001"],
            attribution_note="测试归因说明",
            confidence=0.7
        ),
    ]

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        output_path = f.name

    try:
        create_appeal_document(results, output_path)

        from docx import Document
        doc = Document(output_path)

        # 验证有内容（至少标题和正文）
        all_text = " ".join([p.text for p in doc.paragraphs])
        assert len(all_text) > 0, "文档应包含内容"

        # 验证有表格
        tables = doc.tables
        assert len(tables) >= 1, "应有汇总表"

        print("测试通过：文档结构完整")

    finally:
        if os.path.exists(output_path):
            os.unlink(output_path)


if __name__ == "__main__":
    test_create_appeal_document()
    test_generate_appeal_reason()
    test_document_structure()
    print("所有测试通过！")