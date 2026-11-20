"""
Unit and integration tests for Autonomous Contract Anomaly & Compliance Engine.
"""

import pytest
from compliance_audit import (
    ContractComplianceAuditEngine,
    RiskSeverity,
    build_sample_vendor_master_agreement,
)


def test_predatory_contract_anomalies_detected():
    engine, draft_text = build_sample_vendor_master_agreement()
    report = engine.audit_contract_text(draft_text)

    # Must flag high risk
    assert report.overall_risk_score > 50.0
    assert report.risk_level == "CRITICAL / HIGH RISK"
    assert report.critical_blockers_count >= 2

    # Verify specific anomalies flagged
    flagged_cats = {a.category for a in report.anomalies}
    assert "Limitation of Liability" in flagged_cats
    assert "Termination" in flagged_cats
    assert "Intellectual Property" in flagged_cats


def test_gdpr_ccpa_gap_detection():
    engine, draft_text = build_sample_vendor_master_agreement()
    report = engine.audit_contract_text(draft_text)

    matrix = report.compliance_matrix
    gdpr_reqs = matrix["GDPR (Article 28 DPA)"]
    ccpa_reqs = matrix["CCPA / CPRA Service Provider"]

    # 72 hour breach window was phrased as 'promptly when commercially feasible' -> must be unsatisfied
    breach_req = [r for r in gdpr_reqs if "72h" in r.title][0]
    assert breach_req.satisfied is False

    # Sub-processor consent was missing -> must be unsatisfied
    sub_proc_req = [r for r in gdpr_reqs if "Sub-processor" in r.title][0]
    assert sub_proc_req.satisfied is False


def test_clean_playbook_compliance():
    engine = ContractComplianceAuditEngine("Fully Compliant Master Agreement", "Trustworthy Vendor LLC")
    clean_text = """
    1. LIABILITY: Neither party aggregate liability shall exceed the total fees paid in the preceding 12 months.
    2. TERMINATION: Mutual termination upon 30 days written notice by either party.
    3. DATA BREACH: Vendor shall notify customer of any security incident or breach within 72 hours without undue delay.
       Vendor shall process customer personal data only on documented instructions as a processor.
       Vendor shall obtain prior written authorization before appointing any sub-processor.
       Upon termination, vendor shall return or delete all personal data.
    4. CCPA: Vendor certifies as a service provider and shall not sell personal information. Vendor will assist with consumer deletion.
    5. IP: Customer ownership of all deliverables as a work made for hire, sole and exclusive property.
    """
    report = engine.audit_contract_text(clean_text)

    assert report.overall_risk_score < 30.0
    assert report.critical_blockers_count == 0
    assert report.risk_level == "ACCEPTABLE"
