from app.schemas.redaction import (
    MatchLocation,
    RedactionMatch,
    RedactionMethod,
    RedactionRule,
    RiskLevel,
    RuleType,
)


def test_redaction_rule_defaults_to_enabled_keyword_placeholder():
    rule = RedactionRule(pattern="供应商A")

    assert rule.type == RuleType.KEYWORD
    assert rule.redaction_method == RedactionMethod.PLACEHOLDER
    assert rule.enabled is True


def test_match_stores_masked_preview_without_requiring_sensitive_text():
    match = RedactionMatch(
        rule_id="rule_1",
        matched_text_hash="sha256:example",
        location=MatchLocation(section="body", page=2, paragraph=5),
        context_preview_masked="供应商A 与 [已隐藏] 参与投标",
        risk_level=RiskLevel.MEDIUM,
    )

    assert match.location.page == 2
    assert match.confirmed is True
    assert "已隐藏" in match.context_preview_masked
