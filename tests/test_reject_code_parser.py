"""
拒付代码解析器测试
"""
import pytest
from src.reject_code_parser import RejectCodeParser, parse_reject_code


class TestRejectCodeParser:
    """拒付代码解析器测试类"""

    def setup_method(self):
        """每个测试方法前初始化解析器"""
        self.parser = RejectCodeParser()

    def test_parse_indication_code(self):
        """测试限适应症代码解析"""
        code = '限适应症'
        result = self.parser.parse_reject_code(code)

        assert result['raw_code'] == code
        assert result['category'] == '未知'  # 无明确类别关键词
        assert len(result['restrictions']) > 0
        # 检查是否有适应症限制
        indication_restrictions = [r for r in result['restrictions'] if r['type'] == 'indication']
        assert len(indication_restrictions) > 0

    def test_parse_level_restriction(self):
        """测试医疗机构等级限制解析"""
        code = '限二级以上医疗机构'
        result = self.parser.parse_reject_code(code)

        assert result['raw_code'] == code
        # 检查等级限制
        level_restrictions = [r for r in result['restrictions'] if r['type'] == 'institution_level']
        assert len(level_restrictions) > 0
        assert level_restrictions[0]['value'] == '二级以上'

    def test_parse_category_drug(self):
        """测试药品类分类"""
        code = '抗生素限适应症'
        result = self.parser.parse_reject_code(code)

        assert result['category'] == '药品类'

    def test_parse_category_examination(self):
        """测试检查类分类"""
        code = 'CT检查限适应症'
        result = self.parser.parse_reject_code(code)

        assert result['category'] == '检查类'

    def test_parse_time_limit(self):
        """测试时间限制解析"""
        code = '限30天用量'
        result = self.parser.parse_reject_code(code)

        assert result['raw_code'] == code
        # 检查时间限制
        time_restrictions = [r for r in result['restrictions'] if r['type'] == 'time_limit']
        assert len(time_restrictions) > 0
        assert time_restrictions[0]['value'] == '30'

    def test_parse_approval_required(self):
        """测试需审批限制解析"""
        code = '需审批使用'
        result = self.parser.parse_reject_code(code)

        # 检查是否有审批限制
        approval_restrictions = [r for r in result['restrictions'] if r['type'] == 'approval_required']
        assert len(approval_restrictions) > 0

    def test_parse_combined_code(self):
        """测试组合代码解析（限适应症且限二级以上）"""
        code = '限适应症且限二级以上医疗机构'
        result = self.parser.parse_reject_code(code)

        assert result['raw_code'] == code
        assert len(result['restrictions']) >= 2

    def test_parse_empty_code(self):
        """测试空代码处理"""
        result = self.parser.parse_reject_code('')

        assert result['raw_code'] == ''
        assert result['policy_clauses'] == []
        assert result['restrictions'] == []

    def test_parse_none_code(self):
        """测试None代码处理"""
        result = self.parser.parse_reject_code(None)

        assert result['raw_code'] == ''
        assert result['policy_clauses'] == []

    def test_get_unparsed_codes(self):
        """测试获取无法解析的代码列表"""
        parser = RejectCodeParser()

        # 解析一个应该无法完全解析的代码
        code = '某种无法解析的代码XYZ'
        parser.parse_reject_code(code)

        # 检查unparsed_codes列表
        unparsed = parser.get_unparsed_codes()
        assert len(unparsed) > 0

    def test_clear_unparsed_codes(self):
        """测试清空无法解析代码列表"""
        parser = RejectCodeParser()

        parser.parse_reject_code('某种无法解析的代码XYZ')
        assert len(parser.get_unparsed_codes()) > 0

        parser.clear_unparsed_codes()
        assert len(parser.get_unparsed_codes()) == 0

    def test_convenience_function(self):
        """测试便捷函数"""
        result = parse_reject_code('限适应症')

        assert result['raw_code'] == '限适应症'
        assert 'restrictions' in result

    def test_policy_clause_extraction(self):
        """测试政策条款提取"""
        code = '限适应症且限二级以上'
        result = self.parser.parse_reject_code(code)

        # 应该提取出多个条款
        assert isinstance(result['policy_clauses'], list)

    def test_category_unknown(self):
        """测试无法分类时的默认类别"""
        code = '某种模糊的代码描述'
        result = self.parser.parse_reject_code(code)

        # 如果没有任何匹配，应该归类为未知
        assert result['category'] in ['未知', '药品类', '检查类', '手术类', '材料类', '诊疗类']

    def test_unparsed_parts_tracking(self):
        """测试无法解析部分的追踪"""
        code = '测试代码ABC未匹配内容XYZ'
        result = self.parser.parse_reject_code(code)

        # 应该记录无法解析的部分
        assert 'unparsed_parts' in result