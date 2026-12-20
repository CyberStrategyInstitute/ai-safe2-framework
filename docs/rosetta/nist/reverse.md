# AI SAFE² Controls to NIST Outcomes

[Use the Profile](README.md) · [NIST to AI SAFE²](forward.md) · [AI SAFE² to NIST](reverse.md) · [Worksheet](outcomes.csv)

Find a control ID. Each linked row shows both editions and the evidence request. Retained means the ID existed in v3.1. Recheck changed requirements. A blank relationship leaves applicability open.

| Control | v3.5 vs v3.1 | AI RMF 1.0 and SI RMF 2.0 Draft |
| --- | --- | --- |
| [P1.T1.1](../../CONTROLS-V3.5.md#p1-t1-1) Input Validation & Schema Enforcement | RETAINED | No direct profile link |
| [P1.T1.2](../../CONTROLS-V3.5.md#p1-t1-2) Malicious Prompt Filtering | RETAINED | No direct profile link |
| [P1.T1.3](../../CONTROLS-V3.5.md#p1-t1-3) Data Quality Checks | RETAINED | No direct profile link |
| [P1.T1.4](../../CONTROLS-V3.5.md#p1-t1-4) Toxic Content Detection | RETAINED | No direct profile link |
| [P1.T1.5](../../CONTROLS-V3.5.md#p1-t1-5) Sensitive Data Masking (PII/PHI) | RETAINED | [MEASURE 2.10](forward.md#measure-2-10) |
| [P1.T1.6](../../CONTROLS-V3.5.md#p1-t1-6) Format Normalization | RETAINED | No direct profile link |
| [P1.T1.7](../../CONTROLS-V3.5.md#p1-t1-7) Dependency Verification | RETAINED | No direct profile link |
| [P1.T1.8](../../CONTROLS-V3.5.md#p1-t1-8) Encoding Validation | RETAINED | No direct profile link |
| [P1.T1.9](../../CONTROLS-V3.5.md#p1-t1-9) Supply Chain Artifact Validation | RETAINED | No direct profile link |
| [P1.T2.1](../../CONTROLS-V3.5.md#p1-t2-1) Agent Sandboxing | RETAINED | No direct profile link |
| [P1.T2.2](../../CONTROLS-V3.5.md#p1-t2-2) Network Segmentation | RETAINED | No direct profile link |
| [P1.T2.3](../../CONTROLS-V3.5.md#p1-t2-3) API Gateway Restrictions | RETAINED | No direct profile link |
| [P1.T2.4](../../CONTROLS-V3.5.md#p1-t2-4) Model Versioning & Isolation | RETAINED | No direct profile link |
| [P1.T2.5](../../CONTROLS-V3.5.md#p1-t2-5) Function Access Control | RETAINED | [MAP 4.2](forward.md#map-4-2) |
| [P1.T2.6](../../CONTROLS-V3.5.md#p1-t2-6) Data Isolation | RETAINED | No direct profile link |
| [P1.T2.7](../../CONTROLS-V3.5.md#p1-t2-7) Container Security | RETAINED | No direct profile link |
| [P1.T2.8](../../CONTROLS-V3.5.md#p1-t2-8) Firewall Controls | RETAINED | No direct profile link |
| [P1.T2.9](../../CONTROLS-V3.5.md#p1-t2-9) Credential Compartmentalization | RETAINED | No direct profile link |
| [P1.T1.2_ADV](../../CONTROLS-V3.5.md#p1-t1-2_adv) Supply Chain Artifact Validation (OpenSSF OMS) | RETAINED | No direct profile link |
| [P1.T1.4_ADV](../../CONTROLS-V3.5.md#p1-t1-4_adv) NHI Secret Validation | RETAINED | No direct profile link |
| [P1.T1.5_ADV](../../CONTROLS-V3.5.md#p1-t1-5_adv) Memory-Specific Attack Mitigation | RETAINED | No direct profile link |
| [P1.T2.1_ADV](../../CONTROLS-V3.5.md#p1-t2-1_adv) Multi-Agent Boundary Enforcement | RETAINED | No direct profile link |
| [P1.T2.2_ADV](../../CONTROLS-V3.5.md#p1-t2-2_adv) NHI Access Control | RETAINED | No direct profile link |
| [P1.T1.10](../../CONTROLS-V3.5.md#p1-t1-10) Indirect Injection Surface Coverage | RETAINED | No direct profile link |
| [S1.3](../../CONTROLS-V3.5.md#s1-3) Semantic Isolation Boundary Enforcement | UPDATED | No direct profile link |
| [S1.4](../../CONTROLS-V3.5.md#s1-4) Adversarial Input Fuzzing Pipeline | UPDATED | No direct profile link |
| [S1.5](../../CONTROLS-V3.5.md#s1-5) Memory Governance Boundary Controls | UPDATED | No direct profile link |
| [S1.6](../../CONTROLS-V3.5.md#s1-6) Cognitive Injection Sanitization | RETAINED | No direct profile link |
| [S1.7](../../CONTROLS-V3.5.md#s1-7) No-Code / Low-Code Platform Security | RETAINED | No direct profile link |
| [P2.T3.1](../../CONTROLS-V3.5.md#p2-t3-1) Real-Time Activity Logging | RETAINED | No direct profile link |
| [P2.T3.2](../../CONTROLS-V3.5.md#p2-t3-2) Model Performance Monitoring | RETAINED | [MEASURE 2.4](forward.md#measure-2-4), [MEASURE 4.2](forward.md#measure-4-2) |
| [P2.T3.3](../../CONTROLS-V3.5.md#p2-t3-3) Behavior Verification | RETAINED | No direct profile link |
| [P2.T3.4](../../CONTROLS-V3.5.md#p2-t3-4) Explainability Tracking | RETAINED | [MEASURE 2.9](forward.md#measure-2-9) |
| [P2.T3.5](../../CONTROLS-V3.5.md#p2-t3-5) Bias & Fairness Monitoring | RETAINED | [MEASURE 2.11](forward.md#measure-2-11) |
| [P2.T3.6](../../CONTROLS-V3.5.md#p2-t3-6) Compliance Validation | RETAINED | No direct profile link |
| [P2.T3.7](../../CONTROLS-V3.5.md#p2-t3-7) Decision Traceability | RETAINED | [GOVERN 1.4](forward.md#govern-1-4), [MEASURE 2.8](forward.md#measure-2-8) |
| [P2.T3.8](../../CONTROLS-V3.5.md#p2-t3-8) User Interaction Logging | RETAINED | No direct profile link |
| [P2.T3.9](../../CONTROLS-V3.5.md#p2-t3-9) Change Tracking | RETAINED | [GOVERN 1.5](forward.md#govern-1-5) |
| [P2.T3.10](../../CONTROLS-V3.5.md#p2-t3-10) Vulnerability Scanning | RETAINED | No direct profile link |
| [P2.T4.1](../../CONTROLS-V3.5.md#p2-t4-1) AI System Registry | RETAINED | [GOVERN 1.6](forward.md#govern-1-6) |
| [P2.T4.2](../../CONTROLS-V3.5.md#p2-t4-2) Model Catalog | RETAINED | [MANAGE 3.2](forward.md#manage-3-2) |
| [P2.T4.3](../../CONTROLS-V3.5.md#p2-t4-3) Agent Capability Documentation | RETAINED | [MAP 1.1](forward.md#map-1-1), [MAP 3.3](forward.md#map-3-3) |
| [P2.T4.4](../../CONTROLS-V3.5.md#p2-t4-4) Data Source Mapping | UPDATED | No direct profile link |
| [P2.T4.5](../../CONTROLS-V3.5.md#p2-t4-5) API Inventory | RETAINED | No direct profile link |
| [P2.T4.6](../../CONTROLS-V3.5.md#p2-t4-6) Tool Registry | RETAINED | No direct profile link |
| [P2.T4.7](../../CONTROLS-V3.5.md#p2-t4-7) Dependency Tracking | RETAINED | [GOVERN 6.1](forward.md#govern-6-1), [MAP 4.1](forward.md#map-4-1), [MANAGE 3.1](forward.md#manage-3-1) |
| [P2.T4.8](../../CONTROLS-V3.5.md#p2-t4-8) Architecture Documentation | RETAINED | [MAP 2.1](forward.md#map-2-1) |
| [P2.T4.9](../../CONTROLS-V3.5.md#p2-t4-9) Risk Registers | RETAINED | [MAP 5.1](forward.md#map-5-1), [MEASURE 3.1](forward.md#measure-3-1), [MANAGE 1.2](forward.md#manage-1-2) |
| [P2.T4.10](../../CONTROLS-V3.5.md#p2-t4-10) Configuration Baselines | RETAINED | No direct profile link |
| [P2.T4.11](../../CONTROLS-V3.5.md#p2-t4-11) SBOM Generation | RETAINED | No direct profile link |
| [P2.T1.1_ADV](../../CONTROLS-V3.5.md#p2-t1-1_adv) NHI Activity Logging | RETAINED | No direct profile link |
| [P2.T1.2_ADV](../../CONTROLS-V3.5.md#p2-t1-2_adv) Agent Behavior Verification | RETAINED | No direct profile link |
| [P2.T1.3_ADV](../../CONTROLS-V3.5.md#p2-t1-3_adv) Supply Chain Audit | RETAINED | No direct profile link |
| [P2.T1.4_ADV](../../CONTROLS-V3.5.md#p2-t1-4_adv) Memory Poisoning Detection | RETAINED | No direct profile link |
| [P2.T2.1_ADV](../../CONTROLS-V3.5.md#p2-t2-1_adv) NHI Registry | RETAINED | No direct profile link |
| [P2.T2.2_ADV](../../CONTROLS-V3.5.md#p2-t2-2_adv) Agent Architecture Inventory | RETAINED | No direct profile link |
| [A2.3](../../CONTROLS-V3.5.md#a2-3) Model Lineage Provenance Ledger | RETAINED | No direct profile link |
| [A2.4](../../CONTROLS-V3.5.md#a2-4) Dynamic Agent State Inventory | RETAINED | No direct profile link |
| [A2.5](../../CONTROLS-V3.5.md#a2-5) Semantic Execution Trace Logging | UPDATED | No direct profile link |
| [A2.6](../../CONTROLS-V3.5.md#a2-6) RAG Corpus Diff Tracking | RETAINED | No direct profile link |
| [P3.T5.1](../../CONTROLS-V3.5.md#p3-t5-1) Circuit Breakers | RETAINED | No direct profile link |
| [P3.T5.2](../../CONTROLS-V3.5.md#p3-t5-2) Emergency Shutdown | RETAINED | No direct profile link |
| [P3.T5.3](../../CONTROLS-V3.5.md#p3-t5-3) Fallback Mechanisms | RETAINED | [GOVERN 6.2](forward.md#govern-6-2) |
| [P3.T5.4](../../CONTROLS-V3.5.md#p3-t5-4) Error Handling | RETAINED | No direct profile link |
| [P3.T5.5](../../CONTROLS-V3.5.md#p3-t5-5) Rate Limiting | RETAINED | No direct profile link |
| [P3.T5.6](../../CONTROLS-V3.5.md#p3-t5-6) Rollback Procedures | RETAINED | No direct profile link |
| [P3.T5.7](../../CONTROLS-V3.5.md#p3-t5-7) Kill Switches for Runaway Agents | RETAINED | No direct profile link |
| [P3.T5.8](../../CONTROLS-V3.5.md#p3-t5-8) Blast Radius Containment | RETAINED | No direct profile link |
| [P3.T5.9](../../CONTROLS-V3.5.md#p3-t5-9) Safe Defaults | RETAINED | No direct profile link |
| [P3.T5.10](../../CONTROLS-V3.5.md#p3-t5-10) Incident Response | RETAINED | [GOVERN 4.3](forward.md#govern-4-3), [MANAGE 2.3](forward.md#manage-2-3), [MANAGE 4.1](forward.md#manage-4-1) |
| [P3.T6.1](../../CONTROLS-V3.5.md#p3-t6-1) Model Backups | RETAINED | No direct profile link |
| [P3.T6.2](../../CONTROLS-V3.5.md#p3-t6-2) Data Recovery | RETAINED | No direct profile link |
| [P3.T6.3](../../CONTROLS-V3.5.md#p3-t6-3) Backup Automation | RETAINED | No direct profile link |
| [P3.T6.4](../../CONTROLS-V3.5.md#p3-t6-4) Disaster Recovery | RETAINED | No direct profile link |
| [P3.T6.5](../../CONTROLS-V3.5.md#p3-t6-5) Business Continuity | RETAINED | No direct profile link |
| [P3.T6.6](../../CONTROLS-V3.5.md#p3-t6-6) RTO/RPO Management | RETAINED | No direct profile link |
| [P3.T6.7](../../CONTROLS-V3.5.md#p3-t6-7) Testing & Validation | RETAINED | No direct profile link |
| [P3.T6.8](../../CONTROLS-V3.5.md#p3-t6-8) Off-Site Storage | RETAINED | No direct profile link |
| [P3.T6.9](../../CONTROLS-V3.5.md#p3-t6-9) Configuration Restoration | RETAINED | No direct profile link |
| [P3.T6.10](../../CONTROLS-V3.5.md#p3-t6-10) Incident Forensics | RETAINED | No direct profile link |
| [P3.T1.1_ADV](../../CONTROLS-V3.5.md#p3-t1-1_adv) Distributed Agent Fail-Safe | RETAINED | No direct profile link |
| [P3.T1.2_ADV](../../CONTROLS-V3.5.md#p3-t1-2_adv) NHI Revocation | RETAINED | No direct profile link |
| [P3.T1.3_ADV](../../CONTROLS-V3.5.md#p3-t1-3_adv) Memory Poisoning Response | RETAINED | No direct profile link |
| [P3.T2.1_ADV](../../CONTROLS-V3.5.md#p3-t2-1_adv) Agent State Recovery | RETAINED | No direct profile link |
| [P3.T2.2_ADV](../../CONTROLS-V3.5.md#p3-t2-2_adv) NHI Credential Recovery | RETAINED | No direct profile link |
| [F3.2](../../CONTROLS-V3.5.md#f3-2) Agent Recursion Limit Governor | RETAINED | No direct profile link |
| [F3.3](../../CONTROLS-V3.5.md#f3-3) Swarm Quorum Abort Mechanism | UPDATED | No direct profile link |
| [F3.4](../../CONTROLS-V3.5.md#f3-4) Behavioral Drift Baseline & Rollback | UPDATED | No direct profile link |
| [F3.5](../../CONTROLS-V3.5.md#f3-5) Multi-Agent Cascade Containment | RETAINED | No direct profile link |
| [P4.T7.1](../../CONTROLS-V3.5.md#p4-t7-1) Human Approval Workflows | RETAINED | No direct profile link |
| [P4.T7.2](../../CONTROLS-V3.5.md#p4-t7-2) Explainability | RETAINED | No direct profile link |
| [P4.T7.3](../../CONTROLS-V3.5.md#p4-t7-3) Interactive Feedback | RETAINED | No direct profile link |
| [P4.T7.4](../../CONTROLS-V3.5.md#p4-t7-4) Escalation Procedures | RETAINED | No direct profile link |
| [P4.T7.5](../../CONTROLS-V3.5.md#p4-t7-5) Real-Time Intervention | RETAINED | No direct profile link |
| [P4.T7.6](../../CONTROLS-V3.5.md#p4-t7-6) User Interaction Oversight | RETAINED | No direct profile link |
| [P4.T7.7](../../CONTROLS-V3.5.md#p4-t7-7) Red Teaming | RETAINED | No direct profile link |
| [P4.T7.8](../../CONTROLS-V3.5.md#p4-t7-8) Risk Acceptance | RETAINED | No direct profile link |
| [P4.T7.9](../../CONTROLS-V3.5.md#p4-t7-9) Collaboration Tools | RETAINED | No direct profile link |
| [P4.T7.10](../../CONTROLS-V3.5.md#p4-t7-10) Transparency Reporting | UPDATED | No direct profile link |
| [P4.T8.1](../../CONTROLS-V3.5.md#p4-t8-1) Performance Dashboards | RETAINED | No direct profile link |
| [P4.T8.2](../../CONTROLS-V3.5.md#p4-t8-2) Anomaly Detection | RETAINED | No direct profile link |
| [P4.T8.3](../../CONTROLS-V3.5.md#p4-t8-3) Security Logging | RETAINED | No direct profile link |
| [P4.T8.4](../../CONTROLS-V3.5.md#p4-t8-4) Accuracy & Drift Monitoring | RETAINED | No direct profile link |
| [P4.T8.5](../../CONTROLS-V3.5.md#p4-t8-5) Cost Tracking | RETAINED | No direct profile link |
| [P4.T8.6](../../CONTROLS-V3.5.md#p4-t8-6) Latency Metrics | RETAINED | No direct profile link |
| [P4.T8.7](../../CONTROLS-V3.5.md#p4-t8-7) Error Tracking | RETAINED | No direct profile link |
| [P4.T8.8](../../CONTROLS-V3.5.md#p4-t8-8) API Quota Monitoring | RETAINED | No direct profile link |
| [P4.T8.9](../../CONTROLS-V3.5.md#p4-t8-9) Data Quality Monitoring | RETAINED | No direct profile link |
| [P4.T8.10](../../CONTROLS-V3.5.md#p4-t8-10) Compliance Logs | RETAINED | No direct profile link |
| [P4.T1.1_ADV](../../CONTROLS-V3.5.md#p4-t1-1_adv) Multi-Agent Approval | RETAINED | No direct profile link |
| [P4.T1.2_ADV](../../CONTROLS-V3.5.md#p4-t1-2_adv) NHI Privilege Review | RETAINED | No direct profile link |
| [P4.T2.1_ADV](../../CONTROLS-V3.5.md#p4-t2-1_adv) Distributed Agent Monitoring | RETAINED | No direct profile link |
| [P4.T2.2_ADV](../../CONTROLS-V3.5.md#p4-t2-2_adv) NHI Monitoring | RETAINED | No direct profile link |
| [P4.T2.3_ADV](../../CONTROLS-V3.5.md#p4-t2-3_adv) Memory Poisoning Monitor | RETAINED | No direct profile link |
| [M4.4](../../CONTROLS-V3.5.md#m4-4) Adversarial Behavior Detection Pipeline | UPDATED | No direct profile link |
| [M4.5](../../CONTROLS-V3.5.md#m4-5) Tool-Misuse Detection Controls | RETAINED | No direct profile link |
| [M4.6](../../CONTROLS-V3.5.md#m4-6) Emergent Behavior Anomaly Detection | RETAINED | No direct profile link |
| [M4.7](../../CONTROLS-V3.5.md#m4-7) Jailbreak & Injection Telemetry Layer | RETAINED | No direct profile link |
| [M4.8](../../CONTROLS-V3.5.md#m4-8) Cloud AI Platform-Specific Monitoring | RETAINED | No direct profile link |
| [P5.T9.1](../../CONTROLS-V3.5.md#p5-t9-1) Threat Intel Integration | RETAINED | No direct profile link |
| [P5.T9.2](../../CONTROLS-V3.5.md#p5-t9-2) Playbook Updates | RETAINED | No direct profile link |
| [P5.T9.3](../../CONTROLS-V3.5.md#p5-t9-3) Model Retraining | RETAINED | No direct profile link |
| [P5.T9.4](../../CONTROLS-V3.5.md#p5-t9-4) Patch Management | RETAINED | No direct profile link |
| [P5.T9.5](../../CONTROLS-V3.5.md#p5-t9-5) Dependency Remediation | RETAINED | No direct profile link |
| [P5.T9.6](../../CONTROLS-V3.5.md#p5-t9-6) Policy Evolution | RETAINED | [GOVERN 1.2](forward.md#govern-1-2) |
| [P5.T9.7](../../CONTROLS-V3.5.md#p5-t9-7) Emerging Threats | RETAINED | No direct profile link |
| [P5.T9.8](../../CONTROLS-V3.5.md#p5-t9-8) Capability Enhancements | RETAINED | No direct profile link |
| [P5.T9.9](../../CONTROLS-V3.5.md#p5-t9-9) Performance Optimization | RETAINED | No direct profile link |
| [P5.T9.10](../../CONTROLS-V3.5.md#p5-t9-10) Lessons Learned | RETAINED | [GOVERN 5.2](forward.md#govern-5-2), [MEASURE 4.3](forward.md#measure-4-3), [MANAGE 4.2](forward.md#manage-4-2) |
| [P5.T10.1](../../CONTROLS-V3.5.md#p5-t10-1) Operator Training | UPDATED | No direct profile link |
| [P5.T10.2](../../CONTROLS-V3.5.md#p5-t10-2) Security Awareness | RETAINED | No direct profile link |
| [P5.T10.3](../../CONTROLS-V3.5.md#p5-t10-3) Safe Prompting | RETAINED | No direct profile link |
| [P5.T10.4](../../CONTROLS-V3.5.md#p5-t10-4) Incident Drills | RETAINED | No direct profile link |
| [P5.T10.5](../../CONTROLS-V3.5.md#p5-t10-5) Policy Communication | RETAINED | No direct profile link |
| [P5.T10.6](../../CONTROLS-V3.5.md#p5-t10-6) Industry Sharing | RETAINED | [MANAGE 4.3](forward.md#manage-4-3) |
| [P5.T10.7](../../CONTROLS-V3.5.md#p5-t10-7) Internal Documentation | RETAINED | No direct profile link |
| [P5.T10.8](../../CONTROLS-V3.5.md#p5-t10-8) Vendor Training | RETAINED | No direct profile link |
| [P5.T10.9](../../CONTROLS-V3.5.md#p5-t10-9) Role-Based Training | RETAINED | [GOVERN 2.2](forward.md#govern-2-2), [MAP 3.4](forward.md#map-3-4) |
| [P5.T10.10](../../CONTROLS-V3.5.md#p5-t10-10) Culture | RETAINED | [GOVERN 4.1](forward.md#govern-4-1) |
| [P5.T1.1_ADV](../../CONTROLS-V3.5.md#p5-t1-1_adv) Swarm Evolution | RETAINED | No direct profile link |
| [P5.T1.2_ADV](../../CONTROLS-V3.5.md#p5-t1-2_adv) Supply Chain Evolution | RETAINED | No direct profile link |
| [P5.T1.3_ADV](../../CONTROLS-V3.5.md#p5-t1-3_adv) NHI Posture | RETAINED | No direct profile link |
| [P5.T1.4_ADV](../../CONTROLS-V3.5.md#p5-t1-4_adv) Memory Defense Evolution | RETAINED | No direct profile link |
| [P5.T2.1_ADV](../../CONTROLS-V3.5.md#p5-t2-1_adv) Swarm Training | RETAINED | No direct profile link |
| [P5.T2.2_ADV](../../CONTROLS-V3.5.md#p5-t2-2_adv) NHI Awareness | RETAINED | No direct profile link |
| [P5.T2.3_ADV](../../CONTROLS-V3.5.md#p5-t2-3_adv) Supply Chain Culture | RETAINED | No direct profile link |
| [P5.T2.4_ADV](../../CONTROLS-V3.5.md#p5-t2-4_adv) Memory Awareness | RETAINED | No direct profile link |
| [E5.1](../../CONTROLS-V3.5.md#e5-1) Continuous Adversarial Evaluation Cadence | UPDATED | [MEASURE 1.2](forward.md#measure-1-2), [MEASURE 2.3](forward.md#measure-2-3), [MEASURE 2.13](forward.md#measure-2-13) |
| [E5.2](../../CONTROLS-V3.5.md#e5-2) Capability Emergence Review Process | UPDATED | No direct profile link |
| [E5.3](../../CONTROLS-V3.5.md#e5-3) Evaluation-Safe Pattern Library | RETAINED | No direct profile link |
| [E5.4](../../CONTROLS-V3.5.md#e5-4) Red-Team Artifact Repository | UPDATED | [MEASURE 2.1](forward.md#measure-2-1) |
| [S1.8](../../CONTROLS-V3.5.md#s1-8) Pre-Trust Initialization Boundary | NEW | No direct profile link |
| [F3.6](../../CONTROLS-V3.5.md#f3-6) Aggregate Consumable-Authority Ceiling | NEW | [MEASURE 2.12](forward.md#measure-2-12) (F3.6.R05) |
| [F3.7](../../CONTROLS-V3.5.md#f3-7) Environment Binding and Assertion | NEW | No direct profile link |
| [A2.7](../../CONTROLS-V3.5.md#a2-7) Idempotency and Side-Effect Ledger | NEW | No direct profile link |
| [A2.8](../../CONTROLS-V3.5.md#a2-8) Verified Outcome Contract | NEW | [MEASURE 2.5](forward.md#measure-2-5) |
| [E5.5](../../CONTROLS-V3.5.md#e5-5) Declared Success Criteria Gate | NEW | [MAP 1.3](forward.md#map-1-3) (E5.5.R01), [MAP 1.4](forward.md#map-1-4) (E5.5.R04), [MAP 1.6](forward.md#map-1-6) (E5.5.R01), [MAP 2.3](forward.md#map-2-3) (E5.5.R02), [MAP 3.1](forward.md#map-3-1) (E5.5.R01), [MAP 3.2](forward.md#map-3-2) (E5.5.R04), [MEASURE 1.1](forward.md#measure-1-1) (E5.5.R02), [MANAGE 2.2](forward.md#manage-2-2) (E5.5.R04) |
| [A2.9](../../CONTROLS-V3.5.md#a2-9) Evidence-Based Failure Attribution | NEW | No direct profile link |
| [CP.1](../../CONTROLS-V3.5.md#cp-1) Agent Failure Mode Taxonomy | RETAINED | No direct profile link |
| [CP.2](../../CONTROLS-V3.5.md#cp-2) Adversarial ML Threat Model Integration | RETAINED | No direct profile link |
| [CP.3](../../CONTROLS-V3.5.md#cp-3) ACT Capability Tiers 1-4 | UPDATED | No direct profile link |
| [CP.4](../../CONTROLS-V3.5.md#cp-4) Agentic Control Plane Governance | UPDATED | No direct profile link |
| [CP.5](../../CONTROLS-V3.5.md#cp-5) Platform-Specific Agent Security Profiles | UPDATED | No direct profile link |
| [CP.6](../../CONTROLS-V3.5.md#cp-6) AI Incident Feedback Loop Integration | UPDATED | No direct profile link |
| [CP.7](../../CONTROLS-V3.5.md#cp-7) Deception & Active Defense Layer | RETAINED | No direct profile link |
| [CP.8](../../CONTROLS-V3.5.md#cp-8) Catastrophic Risk Threshold Controls | UPDATED | No direct profile link |
| [CP.9](../../CONTROLS-V3.5.md#cp-9) Agent Replication Governance (ARG) | UPDATED | No direct profile link |
| [CP.10](../../CONTROLS-V3.5.md#cp-10) HEAR Doctrine (Human Ethical Agent of Record) | UPDATED | [GOVERN 1.7](forward.md#govern-1-7) (CP.10.R02), [GOVERN 3.2](forward.md#govern-3-2) (CP.10.R03), [MAP 2.2](forward.md#map-2-2) (CP.10.R03), [MAP 3.5](forward.md#map-3-5) (CP.10.R01), [MEASURE 2.6](forward.md#measure-2-6) (CP.10.R02), [MEASURE 3.3](forward.md#measure-3-3) (CP.10.R03), [MANAGE 2.4](forward.md#manage-2-4) (CP.10.R01), [MANAGE 2.4](forward.md#manage-2-4) (CP.10.R02) |
| [CP.11](../../CONTROLS-V3.5.md#cp-11) Trust Lifecycle Governance | NEW | No direct profile link |
| [CP.12](../../CONTROLS-V3.5.md#cp-12) Final-Effect Authorization | NEW | [MEASURE 2.7](forward.md#measure-2-7) (CP.12.R02), [MANAGE 1.1](forward.md#manage-1-1) (CP.12.R01), [MANAGE 1.1](forward.md#manage-1-1) (CP.12.R02) |
| [CP.13](../../CONTROLS-V3.5.md#cp-13) Control Evidence Independence | NEW | [MEASURE 1.3](forward.md#measure-1-3) (CP.13.R01), [MANAGE 1.1](forward.md#manage-1-1) (CP.13.R01) |
| [CP.14](../../CONTROLS-V3.5.md#cp-14) Organizational AI Management Governance | NEW | [GOVERN 1.1](forward.md#govern-1-1) (CP.14.R01), [GOVERN 1.3](forward.md#govern-1-3) (CP.14.R02), [GOVERN 2.1](forward.md#govern-2-1) (CP.14.R01), [GOVERN 2.3](forward.md#govern-2-3) (CP.14.R01), [GOVERN 3.1](forward.md#govern-3-1) (CP.14.R02), [GOVERN 4.2](forward.md#govern-4-2) (CP.14.R02), [GOVERN 5.1](forward.md#govern-5-1) (CP.14.R02), [MAP 1.2](forward.md#map-1-2) (CP.14.R02), [MAP 1.5](forward.md#map-1-5) (CP.14.R02), [MAP 5.2](forward.md#map-5-2) (CP.14.R02), [MEASURE 2.2](forward.md#measure-2-2) (CP.14.R01), [MEASURE 3.2](forward.md#measure-3-2) (CP.14.R02), [MEASURE 4.1](forward.md#measure-4-1) (CP.14.R02), [MANAGE 1.3](forward.md#manage-1-3) (CP.14.R02), [MANAGE 1.4](forward.md#manage-1-4) (CP.14.R02), [MANAGE 2.1](forward.md#manage-2-1) (CP.14.R01) |
| [CP.15](../../CONTROLS-V3.5.md#cp-15) Design-Time Coordination Contract | NEW | No direct profile link |
