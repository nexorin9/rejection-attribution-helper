"""
Pydantic 数据模型定义
医保结算回传、HIS 医嘱、电子病历诊断的数据模型，含字段校验与类型定义
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class SettlementRecord(BaseModel):
    """医保结算回传模型"""
    settle_id: str = Field(..., description="结算记录ID")
    reject_code: str = Field(..., description="拒付代码")
    reject_reason: str = Field(..., description="拒付原因")
    amount: float = Field(..., description="拒付金额")
    settle_date: str = Field(..., description="结算日期")

    @field_validator('amount')
    @classmethod
    def amount_must_be_positive(cls, v):
        if v < 0:
            raise ValueError('金额必须为正数')
        return v

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SettlementRecord':
        return cls(**data)


class HisOrder(BaseModel):
    """HIS 医嘱模型"""
    order_id: str = Field(..., description="医嘱ID")
    patient_id: str = Field(..., description="患者ID")
    diagnosis_code: Optional[str] = Field(None, description="诊断代码")
    item_code: str = Field(..., description="项目代码")
    order_time: str = Field(..., description="医嘱时间")
    dept: Optional[str] = Field(None, description="科室")

    @field_validator('order_time')
    @classmethod
    def validate_order_time(cls, v):
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
        except ValueError:
            try:
                datetime.strptime(v, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                pass
        return v

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'HisOrder':
        return cls(**data)


class EmrDiagnosis(BaseModel):
    """电子病历诊断模型"""
    emr_id: str = Field(..., description="病历ID")
    patient_id: str = Field(..., description="患者ID")
    diagnosis_code: str = Field(..., description="诊断代码")
    diagnosis_time: str = Field(..., description="诊断时间")
    diagnosis_type: Optional[str] = Field(None, description="诊断类型（主诊/副诊等）")

    @field_validator('diagnosis_time')
    @classmethod
    def validate_diagnosis_time(cls, v):
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
        except ValueError:
            try:
                datetime.strptime(v, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                pass
        return v

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EmrDiagnosis':
        return cls(**data)


class AttributionResult(BaseModel):
    """归因结果模型"""
    reject_code: str = Field(..., description="拒付代码")
    related_orders: List[str] = Field(default_factory=list, description="关联医嘱ID列表")
    related_diagnoses: List[str] = Field(default_factory=list, description="关联诊断ID列表")
    attribution_note: str = Field(..., description="归因说明")
    appeal_draft: Optional[str] = Field(None, description="申诉材料草稿")
    confidence: Optional[float] = Field(None, description="归因置信度（0-1）")

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AttributionResult':
        return cls(**data)