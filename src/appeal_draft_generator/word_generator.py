"""
Word 申诉材料生成器
基于归因结果生成 Word 格式申诉材料草稿
"""
from typing import List, Optional
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from src.models import AttributionResult


def create_appeal_document(
    attribution_results: List[AttributionResult],
    output_path: str,
    hospital_name: str = "某市医院",
    title: str = "医保拒付申诉材料"
) -> None:
    """
    创建 Word 格式申诉材料文档

    Args:
        attribution_results: 归因结果列表
        output_path: 输出文件路径
        hospital_name: 医院名称
        title: 文档标题
    """
    doc = Document()

    # 设置页眉
    _set_header(doc, hospital_name)

    # 设置页脚
    _set_footer(doc)

    # 添加标题
    heading = doc.add_heading(title, level=0)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 添加生成日期
    from datetime import datetime
    date_para = doc.add_paragraph(f"生成日期：{datetime.now().strftime('%Y年%m月%d日')}")
    date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()  # 空行

    # 添加拒付汇总表
    _add_summary_table(doc, attribution_results)

    doc.add_paragraph()

    # 添加逐条归因说明
    _add_attribution_details(doc, attribution_results)

    # 保存文档
    doc.save(output_path)


def _set_header(doc: Document, hospital_name: str) -> None:
    """设置页眉"""
    header = doc.sections[0].header
    header_para = header.paragraphs[0]
    header_para.text = hospital_name
    header_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def _set_footer(doc: Document) -> None:
    """设置页脚（页码）"""
    footer = doc.sections[0].footer
    footer_para = footer.paragraphs[0]
    footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 添加页码字段
    run = footer_para.add_run()
    fldChar1 = OxmlElement('w:fldChar')
    fldChar1.set(qn('w:fldCharType'), 'begin')

    instrText = OxmlElement('w:instrText')
    instrText.set(qn('xml:space'), 'preserve')
    instrText.text = "PAGE"

    fldChar2 = OxmlElement('w:fldChar')
    fldChar2.set(qn('w:fldCharType'), 'separate')

    fldChar3 = OxmlElement('w:fldChar')
    fldChar3.set(qn('w:fldCharType'), 'end')

    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def _add_summary_table(doc: Document, results: List[AttributionResult]) -> None:
    """添加拒付汇总表"""
    doc.add_heading("拒付汇总", level=1)

    # 创建表格
    table = doc.add_table(rows=1, cols=4)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # 表头
    header_cells = table.rows[0].cells
    headers = ["拒付代码", "关联医嘱数", "关联诊断数", "归因说明概要"]
    for i, header in enumerate(headers):
        header_cells[i].text = header
        _set_cell_bold(header_cells[i])

    # 数据行
    for result in results:
        row = table.add_row().cells
        row[0].text = result.reject_code
        row[1].text = str(len(result.related_orders))
        row[2].text = str(len(result.related_diagnoses))
        # 归因说明概要（截取前50字）
        note_preview = result.attribution_note[:50] + "..." if len(result.attribution_note) > 50 else result.attribution_note
        row[3].text = note_preview


def _add_attribution_details(doc: Document, results: List[AttributionResult]) -> None:
    """添加逐条归因说明"""
    doc.add_heading("逐条归因说明", level=1)

    for idx, result in enumerate(results, 1):
        # 拒付代码小标题
        doc.add_heading(f"第 {idx} 条 - 拒付代码：{result.reject_code}", level=2)

        # 关联医嘱
        doc.add_heading("关联医嘱明细", level=3)
        if result.related_orders:
            for order_id in result.related_orders:
                para = doc.add_paragraph(f"• 医嘱ID: {order_id}", style='List Bullet')
        else:
            para = doc.add_paragraph("• 无关联医嘱")

        # 关联诊断
        doc.add_heading("关联诊断明细", level=3)
        if result.related_diagnoses:
            for diag_id in result.related_diagnoses:
                para = doc.add_paragraph(f"• 诊断ID: {diag_id}", style='List Bullet')
        else:
            para = doc.add_paragraph("• 无关联诊断")

        # 归因说明
        doc.add_heading("归因说明", level=3)
        para = doc.add_paragraph(result.attribution_note)

        # 置信度
        if result.confidence is not None:
            conf_text = "低" if result.confidence < 0.5 else "中" if result.confidence < 0.8 else "高"
            para = doc.add_paragraph(f"置信度：{conf_text}（{result.confidence:.2f}）")

        # 建议申诉理由
        doc.add_heading("建议申诉理由", level=3)
        appeal_reason = _generate_appeal_reason(result)
        para = doc.add_paragraph(appeal_reason)

        doc.add_paragraph()  # 条目间空行


def _generate_appeal_reason(result: AttributionResult) -> str:
    """生成建议申诉理由"""
    reasons = []

    if result.related_orders:
        reasons.append(f"涉及医嘱 {len(result.related_orders)} 条，经查与诊断相关，非违规使用")

    if result.related_diagnoses:
        reasons.append(f"对应诊断 {len(result.related_diagnoses)} 项，属医保目录内诊疗项目")

    if not reasons:
        reasons.append("经核查，相关费用符合医保报销规定，请求予以支付")

    return "；".join(reasons)


def _set_cell_bold(cell) -> None:
    """设置单元格文字加粗"""
    for paragraph in cell.paragraphs:
        for run in paragraph.runs:
            run.bold = True