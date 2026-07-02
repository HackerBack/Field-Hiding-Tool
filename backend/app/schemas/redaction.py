from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class RuleType(str, Enum):
    KEYWORD = "keyword"
    REGEX = "regex"
    TEMPLATE = "template"


class RedactionMethod(str, Enum):
    PLACEHOLDER = "placeholder"
    MASK = "mask"
    BLACK_BOX = "black_box"
    DELETE = "delete"
    STRUCTURED_ALIAS = "structured_alias"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class MatchLocation(BaseModel):
    section: str = Field(description="Document section, such as body, table, header, or footer.")
    page: Optional[int] = Field(default=None, ge=1)
    paragraph: Optional[int] = Field(default=None, ge=0)
    table: Optional[int] = Field(default=None, ge=0)
    cell: Optional[str] = None


class RedactionRule(BaseModel):
    pattern: str = Field(min_length=1)
    type: RuleType = RuleType.KEYWORD
    redaction_method: RedactionMethod = RedactionMethod.PLACEHOLDER
    enabled: bool = True


class RedactionMatch(BaseModel):
    rule_id: str
    matched_text_hash: str
    location: MatchLocation
    context_preview_masked: str
    risk_level: RiskLevel
    redaction_method: RedactionMethod = RedactionMethod.PLACEHOLDER
    confirmed: bool = True
