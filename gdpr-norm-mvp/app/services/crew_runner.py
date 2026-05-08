from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from app.schemas import ReviewReport, SubmissionCreate, RiskLevel, Finding, AppliedRule, MaterialClassification
from app.services.azure_config import azure_env_ready, build_azure_llm
from app.services.compliance_engine import DeterministicComplianceEngine
from app.services.debug_logger import LocalTraceLogger
from pydantic import BaseModel, Field
import uuid
from datetime import datetime

class CrewFinding(BaseModel):
    rule_id: str
    matched_text: str
    rationale: str
    suggested_replacement: str | None = None
    issue_type: str
    risk_level: str

class CrewMissingRequirement(BaseModel):
    requirement: str
    rationale: str
    suggested_replacement: str
    risk_level: str
    rule_id: str

class CrewReportOutput(BaseModel):
    overall_risk: str
    summary: str
    findings: List[CrewFinding]
    missing_requirements: List[CrewMissingRequirement]
    suggested_rewrite: str

try:
    from crewai import Agent, Crew, Process, Task
except ImportError:  # pragma: no cover
    Agent = Crew = Process = Task = None


class CrewRunner:
    def __init__(self, rules: List[Dict[str, Any]]):
        self.rules = rules
        self.engine = DeterministicComplianceEngine(rules)
        self.trace_logger = LocalTraceLogger(os.getenv("CREW_TRACE_LOG"))
        self.agent_verbose = os.getenv("CREW_AGENT_VERBOSE", "true").lower() == "true"
        self.crew_verbose = os.getenv("CREW_VERBOSE", "false").lower() == "true"
        self.output_log_file = os.getenv("CREW_OUTPUT_LOG_FILE") or None
        self.azure_env_ready = azure_env_ready()
        self.azure_llm = build_azure_llm()

    def _crewai_available(self) -> bool:
        return all(item is not None for item in (Agent, Crew, Process, Task)) and self.azure_llm is not None

    def run_review(self, submission: SubmissionCreate) -> ReviewReport:
        self.trace_logger.log_submission(submission)
        if self._crewai_available():
            result = self._run_crewai(submission)
            self.trace_logger.log_result(result)
            return result
        if self.azure_env_ready and self.azure_llm is None:
            self.trace_logger.log_fallback("Azure environment is set but Azure AI Inference dependency is missing; using deterministic engine")
        else:
            self.trace_logger.log_fallback("CrewAI unavailable or Azure OpenAI environment variables missing; using deterministic engine")
        result = self.engine.review(submission)
        self.trace_logger.log_result(result)
        return result

    def revise_content(self, submission: SubmissionCreate, report: ReviewReport, human_comment: str) -> str:
        cleaned_comment = human_comment.strip()
        if self.azure_llm is not None:
            try:
                result = self._revise_with_llm(submission, report, cleaned_comment)
                if result:
                    return result
            except Exception as exc:
                self.trace_logger.log_fallback(f"AI revision generation failed: {exc}")
        return self.engine.revise_content(submission.content, report.findings, cleaned_comment)

    def _revise_with_llm(self, submission: SubmissionCreate, report: ReviewReport, human_comment: str) -> str:
        findings_text = "\n".join(
            f"- [{finding.risk_level.value}] {finding.title}: {finding.matched_text} -> {finding.suggested_replacement or finding.suggested_fix}"
            for finding in report.findings
        ) or "- No structured findings were recorded."
        prompt = (
            "You are revising a GDPR-related document. Return only the fully revised document text with no markdown fences or explanations. "
            "Preserve the original language, keep sections that do not need changes, apply the human review comment as the highest priority, "
            "and use the compliance findings as supporting guidance.\n\n"
            f"Human review comment:\n{human_comment or 'No additional human comment provided.'}\n\n"
            f"Compliance findings:\n{findings_text}\n\n"
            f"Original document:\n{submission.content}"
        )
        revised = self.azure_llm.call(prompt).strip()
        return revised

    def _run_crewai(self, submission: SubmissionCreate) -> ReviewReport:
        # 1. 运行确定性规则引擎进行初筛
        preliminary_report = self.engine.review(submission)
        
        preliminary_findings_text = "【自动化规则检查系统的初步发现】\n"
        if preliminary_report.findings:
            for f in preliminary_report.findings:
                preliminary_findings_text += f"- 命中规则: {f.rule_id} ({f.title})\n  风险片段: '{f.matched_text}'\n  修改建议: {f.suggested_replacement or '无'}\n"
        else:
            preliminary_findings_text += "- 未发现明显的规则匹配风险。\n"

        if preliminary_report.missing_requirements:
            preliminary_findings_text += "\n【自动化规则检查系统提示的缺失项】\n"
            for req in preliminary_report.missing_requirements:
                preliminary_findings_text += f"- 缺失项: {req}\n"

        intake_agent = Agent(
            role="GDPR 场景识别专员",
            goal="识别文本涉及的个人数据处理场景、数据类型和适用 GDPR 要求。",
            backstory="你熟悉 GDPR / DSGVO 的透明度、合法性基础、数据主体权利和跨境传输要求。",
            verbose=self.agent_verbose,
            llm=self.azure_llm,
        )
        reviewer_agent = Agent(
            role="GDPR 合规审查员",
            goal="识别文本中的 GDPR 风险、遗漏义务和不合规表述。",
            backstory="你擅长从 GDPR 关键条款出发审查隐私声明、处理说明和供应商问卷。",
            verbose=self.agent_verbose,
            llm=self.azure_llm,
        )
        report_agent = Agent(
            role="隐私合规报告撰写员",
            goal="输出结构化、简洁、可执行的 GDPR 审查报告。",
            backstory="你负责将审查结果汇总成便于法务、DPO 和业务团队理解的报告。",
            verbose=self.agent_verbose,
            llm=self.azure_llm,
        )
        context = "\n".join(
            f"- {rule['id']}: {rule['normalized_rule']}" for rule in self.rules
        )
        intake_task = Task(
            description=(
                "识别下列文本涉及的 GDPR 场景、数据类型和主体范围：\n"
                f"{submission.content}"
            ),
            expected_output="给出场景分类、是否涉及个人数据、是否可能涉及敏感数据。",
            agent=intake_agent,
        )
        review_task = Task(
            description=(
                "你是一名资深的 GDPR 合规审查专家。请结合以下 GDPR 规则审查目标文本。\n"
                f"【规则说明】\n{context}\n\n"
                f"{preliminary_findings_text}\n\n"
                "【你的核心任务】\n"
                "1. 仔细阅读目标文本，并严格审视上述【自动化初步发现】。\n"
                "2. ⚠️ 过滤误报（False Positives）：初步发现由死板的关键词引擎生成，极可能存在误报。你必须结合全文语义进行“降噪”：\n"
                "   - 如果命中“禁止词汇”，但原文的完整语境是合规的（例如使用了否定句“我们不会...”），你必须剔除该风险。\n"
                "   - 如果提示“缺失项”，但原文已经用其他表述实质性满足了该 GDPR 要求（如通过“履行合同”表达了合法性基础），你必须剔除该缺失项。\n"
                "3. 仅保留那些真正构成 GDPR 违规/遗漏的风险点。\n"
                "4. ⚠️ 极其重要：对于找出的不合规原句，提取的原文片段（matched_text）必须是目标文本中【一字不差】的真实连续子串，绝对不要进行任何翻译、缩写、解释或改写，否则系统将无法在前端UI的高亮中定位。\n"
                "5. 运用你的专业知识进行深度分析，找出自动化系统漏掉的高级合规风险，并在输出时同样遵守上述的原文提取要求。\n"
                "6. ⚠️ 语言一致性：给出的修改建议和补充条款（suggested_replacement）必须使用与目标文本完全相同的语言（例如原文是英语，修改示例也必须是英语）！\n\n"
                f"【目标文本】\n{submission.content}"
            ),
            expected_output="输出经过你严格校验后的真正风险点。列出命中的规则、风险等级、原文片段（必须一字不差）、原因和【与原文同语言】的整改建议。",
            agent=reviewer_agent,
            context=[intake_task],
        )
        report_task = Task(
            description="汇总前两步结果，输出简明 GDPR 合规结论。请务必严格按照 JSON 格式输出结果，不要包含额外的 ```json 代码块包裹，也不要有任何开头/结尾说明。",
            expected_output="""必须严格以纯 JSON 输出，参考以下 Schema 格式：
{
  "overall_risk": "High" | "Medium" | "Low",
  "summary": "审查摘要...",
    "findings": [
    {
      "rule_id": "命中规则ID",
      "matched_text": "原文中不合规的确切短语或句子（必须能直接用 find() 匹配到原文位置，如果无法匹配请保持尽可能短且精准）",
      "rationale": "原因说明",
      "suggested_replacement": "修改建议文本/修改示例（⚠️必须使用与原文完全相同的语言）",
      "issue_type": "风险类型",
      "risk_level": "风险等级"
    }
  ],
  "missing_requirements": [
    {
      "requirement": "缺失的必需项",
      "rationale": "原因说明",
      "suggested_replacement": "建议补充的条款文本/修改示例（⚠️必须使用与原文完全相同的语言）",
      "risk_level": "风险等级",
      "rule_id": "对应规则ID"
    }
  ],
  "missing_requirements": [
    {
      "requirement": "缺失的必需项",
      "rationale": "原因说明",
      "suggested_replacement": "建议补充的条款文本",
      "risk_level": "风险等级",
      "rule_id": "对应规则ID"
    }
  ],
  "suggested_rewrite": "整体重写建议"
}
""",
            agent=report_agent,
            context=[intake_task, review_task],
        )
        crew = Crew(
            agents=[intake_agent, reviewer_agent, report_agent],
            tasks=[intake_task, review_task, report_task],
            process=Process.sequential,
            verbose=self.crew_verbose,
            output_log_file=self.output_log_file,
            step_callback=self.trace_logger.step_callback if self.trace_logger.enabled else None,
            task_callback=self.trace_logger.task_callback if self.trace_logger.enabled else None,
        )
        try:
            crew_output = crew.kickoff()
            self.trace_logger.log_event("crew_output", {"crew_output": str(crew_output)})
            print(f"CrewAI Kickoff Type: {type(crew_output)}")
            
            # Print raw output to console for debugging
            raw_output = str(crew_output)
            print(f"Raw Output Snippet: {raw_output[:500]}")
            
            # Older crewai kickoff returns a string instead of CrewOutput
            if isinstance(crew_output, str) or str(type(crew_output)) == "<class 'crewai.crew.CrewOutput'>" or hasattr(crew_output, 'raw'):
                import json
                try:
                    # Extract string value depending on crewai version type
                    raw_str = crew_output if isinstance(crew_output, str) else getattr(crew_output, 'raw', str(crew_output))
                    
                    # Try to extract JSON from string output if it returned markdown
                    import re
                    json_str = raw_str
                    match = re.search(r'```(?:json)?\n(.*?)\n```', raw_str, re.DOTALL)
                    if match:
                        json_str = match.group(1)
                    
                    # Also try to find a JSON object directly
                    if not json_str.strip().startswith('{'):
                        match_obj = re.search(r'(\{.*\})', raw_str, re.DOTALL)
                        if match_obj:
                            json_str = match_obj.group(1)
                    
                    data = json.loads(json_str)
                    structured = CrewReportOutput(**data)
                except Exception as e:
                    print(f"FAILED TO PARSE CREW OUTPUT: {e}")
                    self.trace_logger.log_fallback(f"Failed to parse string output to Pydantic: {e}")
                    return self.engine.review(submission)
            # Parse the CrewOutput object which contains pydantic output
            elif hasattr(crew_output, "pydantic") and isinstance(crew_output.pydantic, CrewReportOutput):
                structured = crew_output.pydantic
            else:
                # Fallback if Pydantic output failed
                return self.engine.review(submission)
        except Exception as e:
            print(f"CREW EXECUTION FAILED: {e}")
            self.trace_logger.log_fallback(f"CrewAI execution failed: {e}")
            return self.engine.review(submission)

        submission_id = str(uuid.uuid4())
        
        findings = []
        applied_rules = []
        missing_requirements = []
        applied_rule_ids = set()
        
        # Helper to convert risk string to enum
        def parse_risk(r: str) -> RiskLevel:
            r_lower = r.lower()
            if "high" in r_lower or "高" in r_lower: return RiskLevel.high
            if "low" in r_lower or "低" in r_lower: return RiskLevel.low
            return RiskLevel.medium

        overall_risk = parse_risk(structured.overall_risk)
        
        # Process inline findings
        for f in structured.findings:
            if f.rule_id not in applied_rule_ids:
                applied_rule_ids.add(f.rule_id)
                rule = next((r for r in self.rules if r["id"] == f.rule_id), None)
                if rule:
                    applied_rules.append(AppliedRule(
                        rule_id=rule["id"],
                        title=rule["title"],
                        severity=parse_risk(f.risk_level),
                        rationale=rule["normalized_rule"],
                    ))
            
            line_number, start_offset, end_offset, location_label = self.engine._locate_text(submission.content, f.matched_text)
            
            findings.append(Finding(
                rule_id=f.rule_id,
                title=next((r["title"] for r in self.rules if r["id"] == f.rule_id), "GDPR 风险"),
                risk_level=parse_risk(f.risk_level),
                issue_type=f.issue_type,
                matched_text=f.matched_text,
                rationale=f.rationale,
                suggested_fix="补充或更正相关 GDPR 合规说明。",
                suggested_replacement=f.suggested_replacement,
                location_label=location_label,
                line_number=line_number,
                start_offset=start_offset,
                end_offset=end_offset,
                confidence=0.9
            ))
            
        # Process missing requirements
        for m in structured.missing_requirements:
            if m.rule_id not in applied_rule_ids:
                applied_rule_ids.add(m.rule_id)
                rule = next((r for r in self.rules if r["id"] == m.rule_id), None)
                if rule:
                    applied_rules.append(AppliedRule(
                        rule_id=rule["id"],
                        title=rule["title"],
                        severity=parse_risk(m.risk_level),
                        rationale=rule["normalized_rule"],
                    ))
            
            missing_requirements.append(m.requirement)
            
            line_number, start_offset, end_offset, location_label = self.engine._find_line_insert_position(submission.content, m.requirement)
            
            findings.append(Finding(
                rule_id=m.rule_id,
                title=next((r["title"] for r in self.rules if r["id"] == m.rule_id), "缺失项"),
                risk_level=parse_risk(m.risk_level),
                issue_type="missing_requirement",
                matched_text=m.requirement,
                rationale=m.rationale,
                suggested_fix="补充必要的 GDPR 合规信息。",
                suggested_replacement=m.suggested_replacement,
                location_label=location_label,
                line_number=line_number,
                start_offset=start_offset,
                end_offset=end_offset,
                confidence=0.88
            ))
            
        classification = self.engine.classify(submission)
            
        return ReviewReport(
            submission_id=submission_id,
            overall_risk=overall_risk,
            summary=structured.summary,
            classification=classification,
            applied_rules=applied_rules,
            findings=findings,
            missing_requirements=sorted(set(missing_requirements)),
            revision_instructions=[],
            suggested_rewrite=structured.suggested_rewrite,
            generated_at=datetime.utcnow()
        )
