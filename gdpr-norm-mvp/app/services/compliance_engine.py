from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from app.schemas import (
    AppliedRule,
    Finding,
    MaterialClassification,
    ReviewReport,
    RiskLevel,
    SubmissionCreate,
)


SEVERITY_ORDER = {
    RiskLevel.low: 1,
    RiskLevel.medium: 2,
    RiskLevel.high: 3,
}


class DeterministicComplianceEngine:
    def __init__(self, rules: List[Dict[str, Any]]):
        self.rules = rules

    def classify(self, submission: SubmissionCreate) -> MaterialClassification:
        content_lower = submission.content.lower()
        includes_personal_data = any(
            token in content_lower
            for token in [
                "姓名",
                "邮箱",
                "手机号",
                "ip 地址",
                "ip address",
                "location data",
                "cookie",
                "email",
                "name",
                "identifier",
            ]
        )
        special_category = any(
            token in content_lower
            for token in ["健康", "生物识别", "宗教", "工会", "基因", "医疗", "health", "biometric", "genetic"]
        )
        return MaterialClassification(
            material_type=submission.material_type,
            processing_context=submission.audience_hint or "EU personal data processing",
            includes_personal_data=includes_personal_data,
            likely_special_category_data=special_category,
            confidence=0.87,
        )

    def _find_matches(self, content: str, rule: Dict[str, Any]) -> List[str]:
        content_lower = content.lower()
        matches: List[str] = []
        for pattern in rule.get("prohibited_patterns", []):
            if pattern.lower() in content_lower:
                matches.append(pattern)
        return matches

    def _locate_text(self, content: str, target: str) -> Tuple[Optional[int], Optional[int], Optional[int], str]:
        lowered_content = content.lower()
        lowered_target = target.lower()
        start_offset = lowered_content.find(lowered_target)
        if start_offset == -1:
            return None, None, None, "未定位到具体原文位置"
        end_offset = start_offset + len(target)
        line_number = content.count("\n", 0, start_offset) + 1
        return line_number, start_offset, end_offset, f"第 {line_number} 行"

    def _find_line_insert_position(self, content: str, requirement: str = "") -> Tuple[Optional[int], Optional[int], Optional[int], str]:
        if not content:
            return None, None, None, "文末补充"
            
        content_lower = content.lower()
        
        # 启发式查找：根据不同的缺失要求，尝试找到原文中合适的章节位置
        heuristics = {
            "processing purpose": ["how we use", "how we process", "purposes of processing", "use your personal data", "how do we use", "information we collect automatically"],
            "lawful basis": ["legal basis", "lawful basis", "how we use", "purposes of processing", "information we obtain from other sources"],
            "right of access": ["your rights", "rights and choices", "data subject rights"],
            "right to erasure": ["your rights", "rights and choices", "data subject rights"],
            "right to object": ["your rights", "rights and choices", "data subject rights"],
            "international transfer safeguard": ["international", "transfer", "cross-border", "where we store", "data processing & transfer"],
            "retention period": ["retention", "how long we keep", "storage", "data security and retention", "how we share"],
            "special category condition": ["special category", "sensitive data", "information you provide directly to us", "personal data we collect"]
        }
        
        keywords = heuristics.get(requirement.lower(), [])
        insert_offset = None
        
        for kw in keywords:
            idx = content_lower.find(kw)
            if idx != -1:
                # 找到该关键字所在章节标题的结尾（通常是紧接着的换行符或段落后）
                newline_idx = content.find('\n', idx)
                if newline_idx != -1:
                    insert_offset = newline_idx + 1
                else:
                    insert_offset = idx + len(kw)
                break
                
        if insert_offset is None:
            insert_offset = len(content)
            
        line_number = content.count("\n", 0, insert_offset) + 1
        
        location_label = f"建议补充至第 {line_number} 行处" if insert_offset < len(content) else "文末补充"
        
        return line_number, insert_offset, insert_offset, location_label

    def _make_replacement(self, matched_text: str, rule: Dict[str, Any], requirement: str | None = None) -> Optional[str]:
        replacements = rule.get("replacement_examples", {})
        if requirement and requirement in replacements:
            return replacements[requirement]
        if matched_text in replacements:
            return replacements[matched_text]
        generic = rule.get("generic_replacement")
        return generic

    def revise_content(self, content: str, findings: List[Finding], human_comment: str) -> str:
        human_comment = human_comment.strip()
        revised = content
        replacement_pairs: List[Tuple[str, str]] = []
        additions: List[str] = []

        for finding in findings:
            replacement = (finding.suggested_replacement or "").strip()
            if finding.issue_type.startswith("missing_"):
                if replacement:
                    additions.append(replacement)
                continue
            matched = finding.matched_text.strip()
            if matched and replacement:
                replacement_pairs.append((matched, replacement))

        # Apply longer replacements first to reduce partial overlap issues.
        for matched, replacement in sorted(replacement_pairs, key=lambda item: len(item[0]), reverse=True):
            revised = revised.replace(matched, replacement)

        unique_additions = []
        for item in additions:
            if item not in unique_additions and item not in revised:
                unique_additions.append(item)
        if human_comment:
            unique_additions.append(f"Please address the reviewer comment: {human_comment}")
        if unique_additions:
            revised = revised.rstrip() + "\n\n" + "\n\n".join(unique_additions)

        return revised

    def review(self, submission: SubmissionCreate) -> ReviewReport:
        submission_id = str(uuid4())
        classification = self.classify(submission)
        findings: List[Finding] = []
        applied_rules: List[AppliedRule] = []
        missing_requirements: List[str] = []
        revision_instructions: List[str] = []
        applied_rule_ids: set[str] = set()

        for rule in self.rules:
            matches = self._find_matches(submission.content, rule)
            severity = RiskLevel(rule.get("severity", "medium"))
            if matches:
                if rule["id"] not in applied_rule_ids:
                    applied_rule_ids.add(rule["id"])
                    applied_rules.append(
                        AppliedRule(
                            rule_id=rule["id"],
                            title=rule["title"],
                            severity=severity,
                            rationale=rule["normalized_rule"],
                        )
                    )
                for matched in matches:
                    line_number, start_offset, end_offset, location_label = self._locate_text(submission.content, matched)
                    suggested_replacement = self._make_replacement(matched, rule)
                    findings.append(
                        Finding(
                            rule_id=rule["id"],
                            title=rule["title"],
                            risk_level=severity,
                            issue_type=rule.get("category", "gdpr_risk"),
                            matched_text=matched,
                            rationale=rule["normalized_rule"],
                            suggested_fix=rule.get("remediation_guidance", "补充或更正相关 GDPR 合规说明。"),
                            suggested_replacement=suggested_replacement,
                            location_label=location_label,
                            line_number=line_number,
                            start_offset=start_offset,
                            end_offset=end_offset,
                            confidence=0.9,
                        )
                    )
                    instruction = f"{location_label}：将“{matched}”修改为更具体、合规的表述"
                    if suggested_replacement:
                        instruction += f"，建议改为“{suggested_replacement}”"
                    revision_instructions.append(instruction)
            for requirement in rule.get("required_requirements", []):
                if requirement and requirement.lower() not in submission.content.lower():
                    missing_requirements.append(requirement)
                    if rule["id"] not in applied_rule_ids:
                        applied_rule_ids.add(rule["id"])
                        applied_rules.append(
                            AppliedRule(
                                rule_id=rule["id"],
                                title=rule["title"],
                                severity=severity,
                                rationale=rule["normalized_rule"],
                            )
                        )
                    line_number, start_offset, end_offset, location_label = self._find_line_insert_position(submission.content, requirement)
                    suggested_replacement = self._make_replacement(requirement, rule, requirement=requirement)
                    findings.append(
                        Finding(
                            rule_id=rule["id"],
                            title=rule["title"],
                            risk_level=severity,
                            issue_type=f"missing_{rule.get('category', 'requirement')}",
                            matched_text=requirement,
                            rationale=f"Missing required GDPR element: {requirement}. {rule['normalized_rule']}",
                            suggested_fix=rule.get("remediation_guidance", "补充必要的 GDPR 合规信息。"),
                            suggested_replacement=suggested_replacement,
                            location_label=location_label,
                            line_number=line_number,
                            start_offset=start_offset,
                            end_offset=end_offset,
                            confidence=0.88,
                        )
                    )
                    instruction = f"{location_label}：补充“{requirement}”相关说明"
                    if suggested_replacement:
                        instruction += f"，建议补充为“{suggested_replacement}”"
                    revision_instructions.append(instruction)

        if not findings:
            overall_risk = RiskLevel.low
            summary = "未发现明显的高风险 GDPR 表述缺陷，但仍建议做法务或 DPO 复核。"
        else:
            overall_risk = max((finding.risk_level for finding in findings), key=lambda level: SEVERITY_ORDER[level])
            summary = f"共识别 {len(findings)} 条 GDPR / DSGVO 风险问题，重点涉及合法性基础、透明度与数据主体权利。"

        suggested_rewrite = "请明确处理目的、合法性基础、保存期限、数据主体权利和国际传输安排，并避免模糊或过度宽泛的处理描述。"

        return ReviewReport(
            submission_id=submission_id,
            overall_risk=overall_risk,
            summary=summary,
            classification=classification,
            applied_rules=applied_rules,
            findings=findings,
            missing_requirements=sorted(set(missing_requirements)),
            revision_instructions=revision_instructions,
            suggested_rewrite=suggested_rewrite,
            generated_at=datetime.utcnow(),
        )
