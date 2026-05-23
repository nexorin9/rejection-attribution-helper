"""
拒付代码解析器
从 reject_code 中提取政策条款引用，解析为结构化字段（条款号、违规描述、限定条件）
"""
from typing import Dict, Any, List, Optional
import re


class RejectCodeParser:
    """拒付代码解析器"""

    # 政策条款提取正则表达式
    POLICY_PATTERNS = [
        # 限适应症相关
        (r'限适应症', 'indication'),
        (r'限(\w+)适应症', 'indication'),
        # 限医疗机构等级
        (r'限二级以上', 'level_2_above'),
        (r'限三级', 'level_3'),
        (r'限二级', 'level_2'),
        (r'限一级', 'level_1'),
        # 限疾病种类
        (r'限(\w+)疾病', 'disease'),
        (r'限(\w+)症', 'disease'),
        # 限操作
        (r'限(\w+)操作', 'operation'),
        # 限用药周期
        (r'限(\d+)天', 'day_limit'),
        (r'限(\d+)次', 'count_limit'),
        # 需审批
        (r'需.?审批', 'approval_required'),
        (r'须.?审批', 'approval_required'),
        # 限人群
        (r'限(\w+)人群', 'population'),
        # 限病情程度
        (r'限病情(\w+)', 'severity'),
    ]

    # 条款分类
    CATEGORY_PATTERNS = {
        '药品类': [
            r'西药', r'中成药', r'中药', r'激素', r'抗生素', r'镇痛',
            r'降压', r'降糖', r'降脂', r'营养', r'维生素'
        ],
        '检查类': [
            r'检查', r'检验', r'化验', r'影像', r'超声', r'CT', r'MRI',
            r'心电图', r'脑电图', r'病理'
        ],
        '手术类': [
            r'手术', r'介入', r'穿刺', r'活检', r'引流', r'换药',
            r'清创', r'切开', r'缝合'
        ],
        '材料类': [
            r'材料', r'耗材', r'植入', r'支架', r'导管', r'纱布',
            r'绷带', r'注射', r'输液'
        ],
        '诊疗类': [
            r'诊疗', r'治疗', r'护理', r'康复', r'中医', r'推拿',
            r'针灸', r'理疗'
        ]
    }

    def __init__(self):
        self.unparsed_codes: List[str] = []

    def parse_reject_code(self, code: str) -> Dict[str, Any]:
        """
        解析拒付代码

        Args:
            code: 拒付代码字符串

        Returns:
            包含解析结果的字典:
            - raw_code: 原始代码
            - policy_clauses: 政策条款列表
            - category: 条款分类
            - restrictions: 限制条件列表
            - unparsed_parts: 无法解析的部分
        """
        if not code or not code.strip():
            return self._empty_result(code)

        code = code.strip()
        result = {
            'raw_code': code,
            'policy_clauses': [],
            'category': '未知',
            'restrictions': [],
            'unparsed_parts': []
        }

        # 提取政策条款
        policy_clauses = self._extract_policy_clauses(code)
        result['policy_clauses'] = policy_clauses

        # 提取限制条件
        restrictions = self._extract_restrictions(code)
        result['restrictions'] = restrictions

        # 分类
        category = self._categorize(code)
        result['category'] = category

        # 记录无法解析的部分
        unparsed = self._find_unparsed_parts(code, policy_clauses, restrictions)
        if unparsed:
            result['unparsed_parts'] = unparsed

        # 如果没有任何解析结果，记录为无法解析
        if not policy_clauses and not restrictions and category == '未知':
            self.unparsed_codes.append(code)
            result['unparsed_parts'] = [code]

        return result

    def _extract_policy_clauses(self, code: str) -> List[Dict[str, str]]:
        """提取政策条款"""
        clauses = []
        for pattern, clause_type in self.POLICY_PATTERNS:
            matches = re.findall(pattern, code)
            for match in matches:
                clause = {
                    'type': clause_type,
                    'match': pattern.replace(r'(\w+)', '').replace(r'(\d+)', ''),
                    'detail': match if isinstance(match, str) else str(match)
                }
                clauses.append(clause)
        return clauses

    def _extract_restrictions(self, code: str) -> List[Dict[str, str]]:
        """提取限制条件"""
        restrictions = []

        # 时间限制
        time_pattern = r'限(\d+)天|限(\d+)次|限(\d+)个?疗程'
        time_matches = re.findall(time_pattern, code)
        for match in time_matches:
            for g in match:
                if g:
                    restrictions.append({
                        'type': 'time_limit',
                        'value': g
                    })

        # 等级限制
        level_pattern = r'限(二级|三级|一级|二级以上)医疗机构'
        level_matches = re.findall(level_pattern, code)
        for match in level_matches:
            restrictions.append({
                'type': 'institution_level',
                'value': match
            })

        # 适应症限制
        indication_pattern = r'限适应症|限(\w+)适应症'
        indication_matches = re.findall(indication_pattern, code)
        for match in indication_matches:
            value = match if isinstance(match, str) and match else '通用'
            restrictions.append({
                'type': 'indication',
                'value': value
            })

        # 审批限制
        approval_pattern = r'需.?审批|须.?审批'
        approval_matches = re.findall(approval_pattern, code)
        for _ in approval_matches:
            restrictions.append({
                'type': 'approval_required',
                'value': '审批'
            })

        return restrictions

    def _categorize(self, code: str) -> str:
        """对拒付代码进行分类"""
        for category, patterns in self.CATEGORY_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, code):
                    return category
        return '未知'

    def _find_unparsed_parts(self, code: str, clauses: List, restrictions: List) -> List[str]:
        """找出无法解析的部分"""
        unparsed = []

        # 移除已解析的部分
        remaining = code
        for clause in clauses:
            match_text = clause.get('match', '')
            if match_text and match_text in remaining:
                remaining = remaining.replace(match_text, '')

        for rest in restrictions:
            rest_type = rest.get('type', '')
            rest_value = rest.get('value', '')
            if rest_value and rest_value in remaining:
                remaining = remaining.replace(rest_value, '')

        # 清理后如果还有剩余内容，可能是无法解析的部分
        remaining = remaining.strip('，,、。.；;')
        if remaining:
            # 分割剩余部分
            parts = re.split(r'[，,、。.；;]+', remaining)
            for part in parts:
                part = part.strip()
                if part and len(part) > 1:
                    unparsed.append(part)

        return unparsed

    def _empty_result(self, code: str) -> Dict[str, Any]:
        """返回空结果"""
        return {
            'raw_code': code or '',
            'policy_clauses': [],
            'category': '未知',
            'restrictions': [],
            'unparsed_parts': []
        }

    def get_unparsed_codes(self) -> List[str]:
        """获取无法解析的代码列表"""
        return self.unparsed_codes.copy()

    def clear_unparsed_codes(self):
        """清空无法解析代码列表"""
        self.unparsed_codes.clear()


def parse_reject_code(code: str) -> Dict[str, Any]:
    """
    便捷函数：解析拒付代码

    Args:
        code: 拒付代码字符串

    Returns:
        解析结果字典
    """
    parser = RejectCodeParser()
    return parser.parse_reject_code(code)


# 测试
if __name__ == '__main__':
    test_codes = [
        '限适应症且限二级以上医疗机构',
        '限三级医院使用',
        '抗生素限适应症',
        '限二级以上医疗机构使用',
        '检查项目限适应症',
        '限30天用量',
        '需审批使用',
        '限病情严重患者'
    ]

    parser = RejectCodeParser()
    for code in test_codes:
        result = parser.parse_reject_code(code)
        print(f"代码: {code}")
        print(f"  分类: {result['category']}")
        print(f"  条款: {result['policy_clauses']}")
        print(f"  限制: {result['restrictions']}")
        print(f"  未解析: {result['unparsed_parts']}")
        print()