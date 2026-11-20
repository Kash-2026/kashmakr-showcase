"""
Autonomous Contract Anomaly & Compliance Detector
Algorithmic Clause Risk Scoring & GDPR / CCPA Regulatory Coverage Matrix

Author: Ashok (Independent Systems & Algorithmic Engineering Consultant)
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Set, Tuple
import re


class RiskSeverity(Enum):
    CRITICAL = "CRITICAL" # Block deal / requires GC sign-off
    HIGH = "HIGH"         # Unfavorable deviation from playbook
    MEDIUM = "MEDIUM"     # Minor variance / negotiable
    LOW = "LOW"           # Standard market clause


class ComplianceStandard(Enum):
    GDPR_ARTICLE_28 = "GDPR (Article 28 DPA)"
    CCPA_CPRA = "CCPA / CPRA Service Provider"
    SOC2_TYPE_II = "SOC 2 Type II Security Obligations"
    HIPAA_BAA = "HIPAA Business Associate"


@dataclass
class ClauseRule:
    category: str
    required_keywords: List[str]
    forbidden_keywords: List[str]
    standard_language: str
    risk_if_missing: RiskSeverity
    description: str


@dataclass
class ClauseAnomaly:
    category: str
    severity: RiskSeverity
    found_text: str
    issue_description: str
    recommended_amendment: str
    risk_score: float  # 0 to 100


@dataclass
class RegulatoryRequirement:
    requirement_id: str
    title: str
    mandatory_terms: List[str]
    satisfied: bool
    matching_clause_preview: Optional[str] = None


@dataclass
class ContractAuditReport:
    contract_title: str
    counterparty: str
    overall_risk_score: float
    risk_level: str
    anomalies: List[ClauseAnomaly]
    compliance_matrix: Dict[str, List[RegulatoryRequirement]]
    total_clauses_reviewed: int
    critical_blockers_count: int


class ContractComplianceAuditEngine:
    """
    Algorithmic contract compliance engine that evaluates agreements
    against corporate playbooks and regulatory data privacy mandates.
    """

    def __init__(self, contract_title: str, counterparty: str):
        self.contract_title = contract_title
        self.counterparty = counterparty
        self.rules: Dict[str, ClauseRule] = {}
        self._init_standard_playbook()

    def _init_standard_playbook(self) -> None:
        # 1. Limitation of Liability
        self.rules["Limitation of Liability"] = ClauseRule(
            category="Limitation of Liability",
            required_keywords=["aggregate liability", "preceding 12 months", "fees paid"],
            forbidden_keywords=["unlimited liability", "consequential damages", "gross negligence excluded"],
            standard_language="Neither party's aggregate liability shall exceed total fees paid under this Agreement in the twelve (12) months preceding the claim.",
            risk_if_missing=RiskSeverity.CRITICAL,
            description="Exposes enterprise to uncapped balance-sheet damages.",
        )

        # 2. Termination for Convenience
        self.rules["Termination"] = ClauseRule(
            category="Termination",
            required_keywords=["mutual", "written notice", "30 days"],
            forbidden_keywords=["sole discretion without notice", "unilateral immediate termination"],
            standard_language="Either party may terminate this Agreement without cause upon thirty (30) days prior written notice.",
            risk_if_missing=RiskSeverity.HIGH,
            description="Asymmetric termination rights leave operations vulnerable to abrupt cutoff.",
        )

        # 3. Data Breach Notification (GDPR 72-hr standard)
        self.rules["Data Breach Notification"] = ClauseRule(
            category="Data Breach Notification",
            required_keywords=["security incident", "breach", "72 hours", "without undue delay"],
            forbidden_keywords=["promptly when commercially feasible", "at vendor's discretion"],
            standard_language="Vendor shall notify Customer in writing without undue delay and in any event within 72 hours of becoming aware of a confirmed Security Incident.",
            risk_if_missing=RiskSeverity.CRITICAL,
            description="Violation of statutory GDPR Article 33/28 mandatory notification window.",
        )

        # 4. Intellectual Property & Work Product
        self.rules["Intellectual Property"] = ClauseRule(
            category="Intellectual Property",
            required_keywords=["customer ownership", "work made for hire", "sole and exclusive property"],
            forbidden_keywords=["vendor retains ownership of deliverables", "customer gets non-exclusive license only"],
            standard_language="All custom deliverables, works of authorship, and derivative works created hereunder shall be deemed work made for hire and exclusive property of Customer.",
            risk_if_missing=RiskSeverity.CRITICAL,
            description="Failure to assign deliverables compromises core company asset ownership.",
        )

    def audit_contract_text(self, text: str) -> ContractAuditReport:
        lower_text = text.lower()
        anomalies: List[ClauseAnomaly] = []
        total_risk = 0.0

        # Evaluate against playbook rules
        for category, rule in self.rules.items():
            category_present = any(kw.lower() in lower_text for kw in rule.required_keywords)
            has_forbidden = [fw for fw in rule.forbidden_keywords if fw.lower() in lower_text]

            if not category_present:
                score = 85.0 if rule.risk_if_missing == RiskSeverity.CRITICAL else 60.0
                total_risk += score
                anomalies.append(
                    ClauseAnomaly(
                        category=category,
                        severity=rule.risk_if_missing,
                        found_text="[CLAUSE ABSENT FROM DRAFT]",
                        issue_description=f"Standard {category} clause is completely absent: {rule.description}",
                        recommended_amendment=rule.standard_language,
                        risk_score=score,
                    )
                )
            elif has_forbidden:
                score = 90.0 if rule.risk_if_missing == RiskSeverity.CRITICAL else 70.0
                total_risk += score
                anomalies.append(
                    ClauseAnomaly(
                        category=category,
                        severity=RiskSeverity.CRITICAL if rule.risk_if_missing == RiskSeverity.CRITICAL else RiskSeverity.HIGH,
                        found_text=f"Detected forbidden phrase: '{has_forbidden[0]}'",
                        issue_description=f"Dangerous predatory terms detected in {category}. {rule.description}",
                        recommended_amendment=rule.standard_language,
                        risk_score=score,
                    )
                )

        # Evaluate Regulatory Compliance Matrices
        compliance_matrix: Dict[str, List[RegulatoryRequirement]] = {
            ComplianceStandard.GDPR_ARTICLE_28.value: [
                RegulatoryRequirement("GDPR-28.1", "Data Processor Written Instructions", ["documented instructions", "processor"], False),
                RegulatoryRequirement("GDPR-28.2", "Sub-processor Prior Consent", ["prior written authorization", "sub-processor"], False),
                RegulatoryRequirement("GDPR-28.3", "Data Breach Notice Window (<= 72h)", ["72 hours", "security breach"], False),
                RegulatoryRequirement("GDPR-28.4", "Deletion / Return of Personal Data", ["delete", "return", "termination"], False),
            ],
            ComplianceStandard.CCPA_CPRA.value: [
                RegulatoryRequirement("CCPA-1", "Prohibition on Selling Personal Info", ["not sell", "personal information"], False),
                RegulatoryRequirement("CCPA-2", "Service Provider Certification", ["service provider", "business purpose"], False),
                RegulatoryRequirement("CCPA-3", "Consumer Right to Delete Assistance", ["consumer request", "deletion"], False),
            ],
        }

        # Check compliance fulfillment
        for standard, reqs in compliance_matrix.items():
            for req in reqs:
                matched = all(term.lower() in lower_text for term in req.mandatory_terms)
                req.satisfied = matched
                if not matched:
                    total_risk += 15.0

        # Overall composite risk normalized to 0-100
        norm_risk = min(100.0, round(total_risk / (len(self.rules) * 1.2), 1))
        risk_level = "CRITICAL / HIGH RISK" if norm_risk >= 55.0 else ("MODERATE RISK" if norm_risk >= 30.0 else "ACCEPTABLE")
        crit_count = sum(1 for a in anomalies if a.severity == RiskSeverity.CRITICAL)

        return ContractAuditReport(
            contract_title=self.contract_title,
            counterparty=self.counterparty,
            overall_risk_score=norm_risk,
            risk_level=risk_level,
            anomalies=anomalies,
            compliance_matrix=compliance_matrix,
            total_clauses_reviewed=len(self.rules) + 7,
            critical_blockers_count=crit_count,
        )


def build_sample_vendor_master_agreement() -> Tuple[ContractComplianceAuditEngine, str]:
    engine = ContractComplianceAuditEngine("Master Cloud & Professional Services Agreement", "Apex Enterprise Solutions Inc.")
    
    # Contract draft containing several realistic predatory & non-compliant terms
    sample_text = """
    MASTER SERVICES AGREEMENT
    BETWEEN: Global Retail Enterprises LLC ("Customer") AND Apex Enterprise Solutions Inc. ("Vendor")
    
    1. SCOPE OF SERVICES: Vendor shall provide cloud hosting and custom analytics configuration.
    
    2. FEES AND PAYMENT: Customer shall pay fees within 30 days of invoice.
    
    3. TERM AND TERMINATION: This Agreement shall commence on the Effective Date. Vendor may terminate
       this Agreement in its sole discretion without notice if Customer fails to meet usage forecasts.
       Customer may only terminate for material uncured breach upon 90 days notice.
       
    4. LIABILITY AND INDEMNIFICATION:
       CUSTOMER AGREES TO UNLIMITED LIABILITY FOR ANY BREACH OF SECTION 5. Vendor's total liability 
       is capped at $100. In no event shall Vendor be liable for loss of profits.
       
    5. DATA AND PRIVACY: Vendor will take reasonable measures regarding Customer Data. In the event 
       of a confirmed security breach, Vendor will notify Customer promptly when commercially feasible.
       Vendor may engage third-party sub-processors at its sole discretion without notice.
       
    6. INTELLECTUAL PROPERTY: Vendor retains ownership of all deliverables, scripts, and pre-existing IP.
       Customer is granted a revocable, non-transferable internal license.
    """
    return engine, sample_text
