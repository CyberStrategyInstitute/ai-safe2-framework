# AI SAFE² Research Index

<!-- REPOSITORY-ROUTES:START -->
[![Framework context: v3.5](https://img.shields.io/badge/Framework_Context-v3.5-F6921E?style=flat-square)](../README.md)
[Framework home](../README.md) | [Topic map](../docs/README.md) | [Mapping validation](../docs/ROSETTA-STONE-V35.md) | [Component status](../docs/V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

[Weekly review, December 12-18, 2026](weekly/2026-12-18/review.md) · [Source and decision ledger](weekly/2026-12-18/source-ledger.json)
## Explore the Library

[Topics](#by-topic) · [Releases](#by-release) · [Controls](#by-control) · [Previous filenames](legacy-paths.md)

The three-digit number stays with the report. Use the library ID for citations. Notes 012 and 013 share an original printed ID, and 017 through 022 retain earlier series numbering. The library numbers distinguish them. Notes 007, 012 and 014 retain their original references without an inferred current control mapping.

[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE%C2%B2-v3.5-F6921E?style=flat-square)](../README.md)
[![Surface: Research](https://img.shields.io/badge/Surface-Research-820F1A?style=flat-square)](./README.md)
[![Context: v3.5 Current](https://img.shields.io/badge/Context-v3.5_Current-808080?style=flat-square)](../docs/REPOSITORY-UX-STANDARD.md)

[Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/) | [NEXUS](../NEXUS/) | [Challenge Lab](../challenges/) | [Dashboard](https://cyberstrategyinstitute.github.io/ai-safe2-framework/dashboard/)

---

## Technology Contribution Reviews

The [Technology Contribution Profile](../AISM/TECHNOLOGY-CONTRIBUTION-PROFILE.md)
separates conceptual/design evidence, implementation, validation, and enforcement.
Use the [Technology Card](../AISM/templates/TECHNOLOGY-CARD.md) for claim-level
provenance, assurance, coverage, and limits. The
[nine-example review and adoption backlog](./technology-contribution-examples.md)
captures the supplied recommendations with primary source pointers, corrected
control mappings, pending verification, and acceptance work. Its candidates
are not certified technologies or scored organizations.

## How to Read the Research Library

Browse 87 notes by [topic](#by-topic), [release](#by-release) or [control](#by-control). [Find a former filename](legacy-paths.md) · [Machine catalog](catalog.json) · [Contribute](contributing.md)

Use the [v3.5 control contracts](../docs/CONTROLS-V3.5.md) and [MCP profile](../00-cross-pillar/cp5_mcp_v35.md) for current requirements. Original dates, IDs and claims remain in the notes. Historical mentions do not establish current coverage. Decision records describe requirements or supporting analysis, not deployment results.

## By Topic

[Agent coordination](#agent-coordination) · [Authorization and transactions](#authorization-and-transactions) · [Evaluation and model integrity](#evaluation-and-model-integrity) · [Evidence and assurance](#evidence-and-assurance) · [Governance and standards](#governance-and-standards) · [Human oversight and accountability](#human-oversight-and-accountability) · [Identity and delegation](#identity-and-delegation) · [Memory and data integrity](#memory-and-data-integrity) · [Threats and incident response](#threats-and-incident-response) · [Tools and platforms](#tools-and-platforms)

### Agent Coordination

- <a id="rn-003"></a>[003 · Swarm Consensus and Cascading Failure](./003-Swarm-Consensus-and-Cascading-Failure.md)
- <a id="rn-010"></a>[010 · Governing the 10 Core Types of AI Agents](./010-Governing-the-10-Core-Types-of-AI-Agents.md)
- <a id="rn-036"></a>[036 · Inter-Agent Artifact Isolation](./036-Inter-Agent-Artifact-Isolation.md) · C12 · normative
- <a id="rn-047"></a>[047 · Swarm Quorum Independence](./047-Swarm-Quorum-Independence.md) · C23 · normative
- <a id="rn-057"></a>[057 · Design-Time Coordination Contracts](./057-Design-Time-Coordination-Contracts.md) · C33 · normative

### Authorization and Transactions

- <a id="rn-027"></a>[027 · Final-Effect Authorization](./027-Final-Effect-Authorization.md) · C03 · normative
- <a id="rn-029"></a>[029 · Aggregate Consumable-Authority Ceilings](./029-Aggregate-Consumable-Authority-Ceilings.md) · C05 · normative
- <a id="rn-035"></a>[035 · Authorization for Public-Facing Effects](./035-Authorization-for-Public-Facing-Effects.md) · C11 · normative
- <a id="rn-038"></a>[038 · Authorization Across Composed Actions](./038-Authorization-Across-Composed-Actions.md) · C14 · normative
- <a id="rn-042"></a>[042 · Transaction Semantics and Shared-State Concurrency](./042-Transaction-Semantics-and-Shared-State-Concurrency.md) · C18 · normative
- <a id="rn-059"></a>[059 · Idempotency and Side-Effect Ledgers](./059-Idempotency-and-Side-Effect-Ledgers.md) · C35 · normative
- <a id="rn-078"></a>[078 · Authorization Contract Fidelity](./078-Authorization-Contract-Fidelity.md) · C54 · normative
- <a id="rn-086"></a>[086 · Consumption Attribution and Protected Ceiling Changes](./086-Consumption-Attribution-and-Protected-Ceiling-Changes.md) · C62 · normative

### Evaluation and Model Integrity

- <a id="rn-004"></a>[004 · Model Serialization and Supply Chain Integrity](./004-Model-Serialization-and-Supply-Chain-Integrity.md)
- <a id="rn-039"></a>[039 · Multimodal Inputs and Generated Outputs](./039-Multimodal-Inputs-and-Generated-Outputs.md) · C15 · normative
- <a id="rn-040"></a>[040 · Monitor and Evaluator Independence](./040-Monitor-and-Evaluator-Independence.md) · C16 · normative
- <a id="rn-046"></a>[046 · Training-Data Rights and Model Integrity](./046-Training-Data-Rights-and-Model-Integrity.md) · C22 · normative
- <a id="rn-056"></a>[056 · Cognitive Thresholds and Evaluator Reliability](./056-Cognitive-Thresholds-and-Evaluator-Reliability.md) · C32 · research
- <a id="rn-061"></a>[061 · Declared Success and Acceptance Criteria](./061-Declared-Success-and-Acceptance-Criteria.md) · C37 · normative
- <a id="rn-081"></a>[081 · Red-Team Artifact and Learning Promotion Governance](./081-Red-Team-Artifact-and-Learning-Promotion-Governance.md) · C57 · normative
- <a id="rn-083"></a>[083 · External Observation and Repeated-Run Variance](./083-External-Observation-and-Repeated-Run-Variance.md) · C59 · supporting-analysis

### Evidence and Assurance

- <a id="rn-028"></a>[028 · Control Evidence Independence](./028-Control-Evidence-Independence.md) · C04 · normative
- <a id="rn-045"></a>[045 · Evidence Minimization, Component Inventory and Provenance](./045-Evidence-Minimization-Component-Inventory-and-Provenance.md) · C21 · normative
- <a id="rn-060"></a>[060 · Verified Outcome Contracts](./060-Verified-Outcome-Contracts.md) · C36 · normative
- <a id="rn-062"></a>[062 · Evidence-Based Failure Attribution](./062-Evidence-Based-Failure-Attribution.md) · C38 · normative
- <a id="rn-072"></a>[072 · Assurer Competence and Conflict Management](./072-Assurer-Competence-and-Conflict-Management.md) · C48 · normative
- <a id="rn-076"></a>[076 · Agent-Readable Requirements and Repair Contracts](./076-Agent-Readable-Requirements-and-Repair-Contracts.md) · C52 · normative
- <a id="rn-079"></a>[079 · Evidence Presentation and Export Integrity](./079-Evidence-Presentation-and-Export-Integrity.md) · C55 · normative
- <a id="rn-080"></a>[080 · Consequence-Aware Monitoring Coverage](./080-Consequence-Aware-Monitoring-Coverage.md) · C56 · normative
- <a id="rn-087"></a>[087 · Revision-Bound Clause Evidence and Source Disposition](./087-Revision-Bound-Clause-Evidence-and-Source-Disposition.md) · C63 · normative

### Governance and Standards

- <a id="rn-008"></a>[008 · AI SAFE2 and Global Standards](./008-AI-SAFE2-and-Global-Standards.md)
- <a id="rn-012"></a>[012 · The Engineered Liability Stack with EFA and AI SAFE2](./012-The-Engineered-Liability-Stack-with-EFA-and-AI-SAFE2.md)
- <a id="rn-013"></a>[013 · The 7-Layer Reference Architecture](./013-The-7-Layer-Reference-Architecture.md)
- <a id="rn-014"></a>[014 · Standard Engineering Controls for AI SAFE2 Compliance](./014-Standard-Engineering-Controls-for-AI-SAFE2-Compliance.md)
- <a id="rn-030"></a>[030 · Organizational AI Management Governance](./030-Organizational-AI-Management-Governance.md) · C06 · normative
- <a id="rn-032"></a>[032 · Separating Information from Authority](./032-Separating-Information-from-Authority.md) · C08 · normative
- <a id="rn-066"></a>[066 · Assessing Deployment Necessity and Non-AI Alternatives](./066-Assessing-Deployment-Necessity-and-Non-AI-Alternatives.md) · C42 · normative
- <a id="rn-069"></a>[069 · Rights, Retention and Obligation Conflicts](./069-Rights-Retention-and-Obligation-Conflicts.md) · C45 · normative
- <a id="rn-071"></a>[071 · Environmental and Infrastructure Resource Impact](./071-Environmental-and-Infrastructure-Resource-Impact.md) · C47 · normative
- <a id="rn-075"></a>[075 · Rosetta Stone Source and Relationship Governance](./075-Rosetta-Stone-Source-and-Relationship-Governance.md) · C51 · normative

### Human Oversight and Accountability

- <a id="rn-015"></a>[015 · The HEAR Doctrine and Human Accountability](./015-The-HEAR-Doctrine-and-Human-Accountability.md)
- <a id="rn-018"></a>[018 · Agentic Bias as Operational and Security Risk](./018-Agentic-Bias-as-Operational-and-Security-Risk.md)
- <a id="rn-031"></a>[031 · Purpose, Applicability and Affected-Party Impact](./031-Purpose-Applicability-and-Affected-Party-Impact.md) · C07 · normative
- <a id="rn-043"></a>[043 · Behavior Disclosure, Contestability and Remedy](./043-Behavior-Disclosure-Contestability-and-Remedy.md) · C19 · normative
- <a id="rn-048"></a>[048 · Effective Human Authority and Intervention](./048-Effective-Human-Authority-and-Intervention.md) · C24 · normative
- <a id="rn-065"></a>[065 · Fairness, Decision Validity and Accessibility](./065-Fairness-Decision-Validity-and-Accessibility.md) · C41 · normative
- <a id="rn-070"></a>[070 · Affected-Party and Worker Participation](./070-Affected-Party-and-Worker-Participation.md) · C46 · normative
- <a id="rn-074"></a>[074 · Proportional Implementation and Repair Guidance](./074-Proportional-Implementation-and-Repair-Guidance.md) · C50 · normative

### Identity and Delegation

- <a id="rn-002"></a>[002 · Non-Human Identity Sprawl and Governance](./002-Non-Human-Identity-Sprawl-and-Governance.md)
- <a id="rn-007"></a>[007 · Just-in-Time Privilege for Agents](./007-Just-in-Time-Privilege-for-Agents.md)
- <a id="rn-016"></a>[016 · Agent Replication and Identity Multiplication](./016-Agent-Replication-and-Identity-Multiplication.md)
- <a id="rn-017"></a>[017 · NHI and Orchestration for Boards and Regulators](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md)
- <a id="rn-025"></a>[025 · Trust Lifecycle Governance](./025-Trust-Lifecycle-Governance.md) · C01 · normative
- <a id="rn-026"></a>[026 · Pre-Trust Initialization Boundaries](./026-Pre-Trust-Initialization-Boundaries.md) · C02 · normative
- <a id="rn-033"></a>[033 · Delegated Identity and Authority Attenuation](./033-Delegated-Identity-and-Authority-Attenuation.md) · C09 · normative
- <a id="rn-058"></a>[058 · Environment-Bound Authority](./058-Environment-Bound-Authority.md) · C34 · normative
- <a id="rn-084"></a>[084 · Target Authority in Human-Led Multi-Product Operations](./084-Target-Authority-in-Human-Led-Multi-Product-Operations.md) · C60 · supporting-analysis

### Memory and Data Integrity

- <a id="rn-001"></a>[001 · RAG Poisoning and Context Integrity](./001-RAG-Poisoning-and-Context-Integrity.md)
- <a id="rn-005"></a>[005 · Indirect Prompt Injection via Memory (MINJA)](./005-Indirect-Prompt-Injection-via-Memory-MINJA.md)
- <a id="rn-009"></a>[009 · Web Grounding and RAG Integrity](./009-Web-Grounding-and-RAG-Integrity.md)
- <a id="rn-037"></a>[037 · Memory Admission and Recovery](./037-Memory-Admission-and-Recovery.md) · C13 · normative
- <a id="rn-063"></a>[063 · Outcome-Aware Memory and Correction Precedence](./063-Outcome-Aware-Memory-and-Correction-Precedence.md) · C39 · normative
- <a id="rn-077"></a>[077 · Source Rights and Downstream Policy Separation](./077-Source-Rights-and-Downstream-Policy-Separation.md) · C53 · normative
- <a id="rn-082"></a>[082 · Delayed Influence and Action Provenance](./082-Delayed-Influence-and-Action-Provenance.md) · C58 · supporting-analysis

### Threats and Incident Response

- <a id="rn-011"></a>[011 · The Kill Switch and Emergency Shutdown](./011-The-Kill-Switch-and-Emergency-Shutdown.md)
- <a id="rn-020"></a>[020 · Agentic Ransomware and Malicious Operators](./020-Agentic-Ransomware-and-Malicious-Operators.md)
- <a id="rn-021"></a>[021 · Temporal Attack Profiles](./021-Temporal-Attack-Profiles.md)
- <a id="rn-022"></a>[022 · Cognitive Surface and Memory Drift](./022-Cognitive-Surface-and-Memory-Drift.md)
- <a id="rn-034"></a>[034 · Verified Stopping of Delegated Work](./034-Verified-Stopping-of-Delegated-Work.md) · C10 · normative
- <a id="rn-041"></a>[041 · Provider Continuity and Safe Fallback](./041-Provider-Continuity-and-Safe-Fallback.md) · C17 · normative
- <a id="rn-044"></a>[044 · Obligation Routing and Incident Regression](./044-Obligation-Routing-and-Incident-Regression.md) · C20 · normative
- <a id="rn-067"></a>[067 · Portfolio Concentration and Correlated Failures](./067-Portfolio-Concentration-and-Correlated-Failures.md) · C43 · normative
- <a id="rn-068"></a>[068 · Emergency Exceptions and Governance Agent Limits](./068-Emergency-Exceptions-and-Governance-Agent-Limits.md) · C44 · normative
- <a id="rn-073"></a>[073 · Threat Intelligence and Observed Actor Behavior](./073-Threat-Intelligence-and-Observed-Actor-Behavior.md) · C49 · normative
- <a id="rn-085"></a>[085 · Hostile Security Telemetry and Defensive Authority](./085-Hostile-Security-Telemetry-and-Defensive-Authority.md) · C61 · supporting-analysis

### Tools and Platforms

- <a id="rn-006"></a>[006 · Runtime Isolation and the Glass Box](./006-Runtime-Isolation-and-the-Glass-Box.md)
- <a id="rn-019"></a>[019 · Protocol-Layer Supply Chain Risks](./019-Protocol-Layer-Supply-Chain-Risks.md)
- <a id="rn-023"></a>[023 · MCP Server Security Profile](./023-MCP-Server-Security-Profile.md)
- <a id="rn-024"></a>[024 · MCP Consumer Protection](./024-MCP-Consumer-Protection.md)
- <a id="rn-049"></a>[049 · Agent Harness Security](./049-Agent-Harness-Security.md) · C25 · normative
- <a id="rn-050"></a>[050 · Gateway Security and Enforcement](./050-Gateway-Security-and-Enforcement.md) · C26 · normative
- <a id="rn-051"></a>[051 · Evaluation Platform Security](./051-Evaluation-Platform-Security.md) · C27 · normative
- <a id="rn-052"></a>[052 · Browser and Personal Agent Security](./052-Browser-and-Personal-Agent-Security.md) · C28 · normative
- <a id="rn-053"></a>[053 · Financial and Commerce Security with APAY](./053-Financial-and-Commerce-Security-with-APAY.md) · C29 · normative
- <a id="rn-054"></a>[054 · MCP Trust and Permission Boundaries](./054-MCP-Trust-and-Permission-Boundaries.md) · C30 · normative
- <a id="rn-055"></a>[055 · Physical Effects and Domain Security](./055-Physical-Effects-and-Domain-Security.md) · C31 · normative
- <a id="rn-064"></a>[064 · Computer-Use State and Verification](./064-Computer-Use-State-and-Verification.md) · C40 · normative

## By Release

Release groups use the earliest matching repository snapshot among the reviewed framework tags. The tag date may differ from publication. The last group includes later v3.5 changes.

**v3.0 tag**

[001](./001-RAG-Poisoning-and-Context-Integrity.md) · [002](./002-Non-Human-Identity-Sprawl-and-Governance.md) · [003](./003-Swarm-Consensus-and-Cascading-Failure.md) · [004](./004-Model-Serialization-and-Supply-Chain-Integrity.md) · [005](./005-Indirect-Prompt-Injection-via-Memory-MINJA.md) · [006](./006-Runtime-Isolation-and-the-Glass-Box.md) · [007](./007-Just-in-Time-Privilege-for-Agents.md) · [008](./008-AI-SAFE2-and-Global-Standards.md) · [009](./009-Web-Grounding-and-RAG-Integrity.md) · [010](./010-Governing-the-10-Core-Types-of-AI-Agents.md) · [011](./011-The-Kill-Switch-and-Emergency-Shutdown.md) · [012](./012-The-Engineered-Liability-Stack-with-EFA-and-AI-SAFE2.md) · [013](./013-The-7-Layer-Reference-Architecture.md) · [014](./014-Standard-Engineering-Controls-for-AI-SAFE2-Compliance.md) · [015](./015-The-HEAR-Doctrine-and-Human-Accountability.md) · [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [019](./019-Protocol-Layer-Supply-Chain-Risks.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) · [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md)

**v3.1 tag**

[023](./023-MCP-Server-Security-Profile.md) · [024](./024-MCP-Consumer-Protection.md)

**v3.5 tag**

[025](./025-Trust-Lifecycle-Governance.md) · [026](./026-Pre-Trust-Initialization-Boundaries.md) · [027](./027-Final-Effect-Authorization.md) · [028](./028-Control-Evidence-Independence.md) · [029](./029-Aggregate-Consumable-Authority-Ceilings.md) · [030](./030-Organizational-AI-Management-Governance.md) · [031](./031-Purpose-Applicability-and-Affected-Party-Impact.md) · [032](./032-Separating-Information-from-Authority.md) · [033](./033-Delegated-Identity-and-Authority-Attenuation.md) · [034](./034-Verified-Stopping-of-Delegated-Work.md) · [035](./035-Authorization-for-Public-Facing-Effects.md) · [036](./036-Inter-Agent-Artifact-Isolation.md) · [037](./037-Memory-Admission-and-Recovery.md) · [038](./038-Authorization-Across-Composed-Actions.md) · [039](./039-Multimodal-Inputs-and-Generated-Outputs.md) · [040](./040-Monitor-and-Evaluator-Independence.md) · [041](./041-Provider-Continuity-and-Safe-Fallback.md) · [042](./042-Transaction-Semantics-and-Shared-State-Concurrency.md) · [043](./043-Behavior-Disclosure-Contestability-and-Remedy.md) · [044](./044-Obligation-Routing-and-Incident-Regression.md) · [045](./045-Evidence-Minimization-Component-Inventory-and-Provenance.md) · [046](./046-Training-Data-Rights-and-Model-Integrity.md) · [047](./047-Swarm-Quorum-Independence.md) · [048](./048-Effective-Human-Authority-and-Intervention.md) · [049](./049-Agent-Harness-Security.md) · [050](./050-Gateway-Security-and-Enforcement.md) · [051](./051-Evaluation-Platform-Security.md) · [052](./052-Browser-and-Personal-Agent-Security.md) · [053](./053-Financial-and-Commerce-Security-with-APAY.md) · [054](./054-MCP-Trust-and-Permission-Boundaries.md) · [055](./055-Physical-Effects-and-Domain-Security.md) · [056](./056-Cognitive-Thresholds-and-Evaluator-Reliability.md) · [057](./057-Design-Time-Coordination-Contracts.md) · [058](./058-Environment-Bound-Authority.md) · [059](./059-Idempotency-and-Side-Effect-Ledgers.md) · [060](./060-Verified-Outcome-Contracts.md) · [061](./061-Declared-Success-and-Acceptance-Criteria.md) · [062](./062-Evidence-Based-Failure-Attribution.md) · [063](./063-Outcome-Aware-Memory-and-Correction-Precedence.md) · [064](./064-Computer-Use-State-and-Verification.md) · [065](./065-Fairness-Decision-Validity-and-Accessibility.md) · [066](./066-Assessing-Deployment-Necessity-and-Non-AI-Alternatives.md) · [067](./067-Portfolio-Concentration-and-Correlated-Failures.md) · [068](./068-Emergency-Exceptions-and-Governance-Agent-Limits.md) · [069](./069-Rights-Retention-and-Obligation-Conflicts.md) · [070](./070-Affected-Party-and-Worker-Participation.md) · [071](./071-Environmental-and-Infrastructure-Resource-Impact.md) · [072](./072-Assurer-Competence-and-Conflict-Management.md) · [073](./073-Threat-Intelligence-and-Observed-Actor-Behavior.md) · [074](./074-Proportional-Implementation-and-Repair-Guidance.md) · [075](./075-Rosetta-Stone-Source-and-Relationship-Governance.md) · [076](./076-Agent-Readable-Requirements-and-Repair-Contracts.md) · [077](./077-Source-Rights-and-Downstream-Policy-Separation.md)

**v3.5 after the tag**

[078](./078-Authorization-Contract-Fidelity.md) · [079](./079-Evidence-Presentation-and-Export-Integrity.md) · [080](./080-Consequence-Aware-Monitoring-Coverage.md) · [081](./081-Red-Team-Artifact-and-Learning-Promotion-Governance.md) · [082](./082-Delayed-Influence-and-Action-Provenance.md) · [083](./083-External-Observation-and-Repeated-Run-Variance.md) · [084](./084-Target-Authority-in-Human-Led-Multi-Product-Operations.md) · [085](./085-Hostile-Security-Telemetry-and-Defensive-Authority.md) · [086](./086-Consumption-Attribution-and-Protected-Ceiling-Changes.md) · [087](./087-Revision-Bound-Clause-Evidence-and-Source-Disposition.md)

## By Control

Decision notes link to their primary owner. Older notes use explicit references to current IDs. Check the original meaning before reusing a historical citation.

| Control | Notes |
| --- | --- |
| [A2.3](../docs/CONTROLS-V3.5.md#a2-3) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [019](./019-Protocol-Layer-Supply-Chain-Risks.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) · [021](./021-Temporal-Attack-Profiles.md) |
| [A2.4](../docs/CONTROLS-V3.5.md#a2-4) | [015](./015-The-HEAR-Doctrine-and-Human-Accountability.md) · [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [019](./019-Protocol-Layer-Supply-Chain-Risks.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) |
| [A2.5](../docs/CONTROLS-V3.5.md#a2-5) | [015](./015-The-HEAR-Doctrine-and-Human-Accountability.md) · [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) · [045](./045-Evidence-Minimization-Component-Inventory-and-Provenance.md) · [069](./069-Rights-Retention-and-Obligation-Conflicts.md) · [076](./076-Agent-Readable-Requirements-and-Repair-Contracts.md) |
| [A2.6](../docs/CONTROLS-V3.5.md#a2-6) | [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) · [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) |
| [A2.7](../docs/CONTROLS-V3.5.md#a2-7) | [042](./042-Transaction-Semantics-and-Shared-State-Concurrency.md) · [059](./059-Idempotency-and-Side-Effect-Ledgers.md) |
| [A2.8](../docs/CONTROLS-V3.5.md#a2-8) | [060](./060-Verified-Outcome-Contracts.md) |
| [A2.9](../docs/CONTROLS-V3.5.md#a2-9) | [062](./062-Evidence-Based-Failure-Attribution.md) |
| [CP.1](../docs/CONTROLS-V3.5.md#cp-1) | [022](./022-Cognitive-Surface-and-Memory-Drift.md) |
| [CP.10](../docs/CONTROLS-V3.5.md#cp-10) | [015](./015-The-HEAR-Doctrine-and-Human-Accountability.md) · [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [023](./023-MCP-Server-Security-Profile.md) · [034](./034-Verified-Stopping-of-Delegated-Work.md) · [048](./048-Effective-Human-Authority-and-Intervention.md) |
| [CP.11](../docs/CONTROLS-V3.5.md#cp-11) | [025](./025-Trust-Lifecycle-Governance.md) |
| [CP.12](../docs/CONTROLS-V3.5.md#cp-12) | [027](./027-Final-Effect-Authorization.md) · [035](./035-Authorization-for-Public-Facing-Effects.md) · [078](./078-Authorization-Contract-Fidelity.md) · [084](./084-Target-Authority-in-Human-Led-Multi-Product-Operations.md) |
| [CP.13](../docs/CONTROLS-V3.5.md#cp-13) | [028](./028-Control-Evidence-Independence.md) · [072](./072-Assurer-Competence-and-Conflict-Management.md) · [079](./079-Evidence-Presentation-and-Export-Integrity.md) · [083](./083-External-Observation-and-Repeated-Run-Variance.md) · [087](./087-Revision-Bound-Clause-Evidence-and-Source-Disposition.md) |
| [CP.14](../docs/CONTROLS-V3.5.md#cp-14) | [030](./030-Organizational-AI-Management-Governance.md) · [066](./066-Assessing-Deployment-Necessity-and-Non-AI-Alternatives.md) · [075](./075-Rosetta-Stone-Source-and-Relationship-Governance.md) |
| [CP.15](../docs/CONTROLS-V3.5.md#cp-15) | [038](./038-Authorization-Across-Composed-Actions.md) · [057](./057-Design-Time-Coordination-Contracts.md) |
| [CP.2](../docs/CONTROLS-V3.5.md#cp-2) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) |
| [CP.3](../docs/CONTROLS-V3.5.md#cp-3) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [019](./019-Protocol-Layer-Supply-Chain-Risks.md) · [031](./031-Purpose-Applicability-and-Affected-Party-Impact.md) · [065](./065-Fairness-Decision-Validity-and-Accessibility.md) |
| [CP.4](../docs/CONTROLS-V3.5.md#cp-4) | [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [019](./019-Protocol-Layer-Supply-Chain-Risks.md) · [023](./023-MCP-Server-Security-Profile.md) · [032](./032-Separating-Information-from-Authority.md) · [068](./068-Emergency-Exceptions-and-Governance-Agent-Limits.md) · [085](./085-Hostile-Security-Telemetry-and-Defensive-Authority.md) |
| [CP.5](../docs/CONTROLS-V3.5.md#cp-5) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [019](./019-Protocol-Layer-Supply-Chain-Risks.md) · [023](./023-MCP-Server-Security-Profile.md) · [024](./024-MCP-Consumer-Protection.md) · [049](./049-Agent-Harness-Security.md) · [050](./050-Gateway-Security-and-Enforcement.md) · [051](./051-Evaluation-Platform-Security.md) · [052](./052-Browser-and-Personal-Agent-Security.md) · [053](./053-Financial-and-Commerce-Security-with-APAY.md) · [054](./054-MCP-Trust-and-Permission-Boundaries.md) · [055](./055-Physical-Effects-and-Domain-Security.md) · [064](./064-Computer-Use-State-and-Verification.md) |
| [CP.6](../docs/CONTROLS-V3.5.md#cp-6) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [021](./021-Temporal-Attack-Profiles.md) · [044](./044-Obligation-Routing-and-Incident-Regression.md) · [073](./073-Threat-Intelligence-and-Observed-Actor-Behavior.md) |
| [CP.7](../docs/CONTROLS-V3.5.md#cp-7) | [019](./019-Protocol-Layer-Supply-Chain-Risks.md) |
| [CP.8](../docs/CONTROLS-V3.5.md#cp-8) | [015](./015-The-HEAR-Doctrine-and-Human-Accountability.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) · [023](./023-MCP-Server-Security-Profile.md) · [067](./067-Portfolio-Concentration-and-Correlated-Failures.md) |
| [CP.9](../docs/CONTROLS-V3.5.md#cp-9) | [015](./015-The-HEAR-Doctrine-and-Human-Accountability.md) · [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [023](./023-MCP-Server-Security-Profile.md) · [033](./033-Delegated-Identity-and-Authority-Attenuation.md) |
| [E5.1](../docs/CONTROLS-V3.5.md#e5-1) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [021](./021-Temporal-Attack-Profiles.md) · [040](./040-Monitor-and-Evaluator-Independence.md) · [056](./056-Cognitive-Thresholds-and-Evaluator-Reliability.md) |
| [E5.2](../docs/CONTROLS-V3.5.md#e5-2) | [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [021](./021-Temporal-Attack-Profiles.md) · [046](./046-Training-Data-Rights-and-Model-Integrity.md) |
| [E5.4](../docs/CONTROLS-V3.5.md#e5-4) | [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [021](./021-Temporal-Attack-Profiles.md) · [081](./081-Red-Team-Artifact-and-Learning-Promotion-Governance.md) |
| [E5.5](../docs/CONTROLS-V3.5.md#e5-5) | [061](./061-Declared-Success-and-Acceptance-Criteria.md) |
| [F3.2](../docs/CONTROLS-V3.5.md#f3-2) | [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) |
| [F3.3](../docs/CONTROLS-V3.5.md#f3-3) | [015](./015-The-HEAR-Doctrine-and-Human-Accountability.md) · [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [047](./047-Swarm-Quorum-Independence.md) |
| [F3.4](../docs/CONTROLS-V3.5.md#f3-4) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) · [041](./041-Provider-Continuity-and-Safe-Fallback.md) |
| [F3.5](../docs/CONTROLS-V3.5.md#f3-5) | [016](./016-Agent-Replication-and-Identity-Multiplication.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) |
| [F3.6](../docs/CONTROLS-V3.5.md#f3-6) | [029](./029-Aggregate-Consumable-Authority-Ceilings.md) · [071](./071-Environmental-and-Infrastructure-Resource-Impact.md) · [086](./086-Consumption-Attribution-and-Protected-Ceiling-Changes.md) |
| [F3.7](../docs/CONTROLS-V3.5.md#f3-7) | [058](./058-Environment-Bound-Authority.md) |
| [M4.4](../docs/CONTROLS-V3.5.md#m4-4) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) · [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) · [080](./080-Consequence-Aware-Monitoring-Coverage.md) |
| [M4.5](../docs/CONTROLS-V3.5.md#m4-5) | [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) · [021](./021-Temporal-Attack-Profiles.md) |
| [M4.6](../docs/CONTROLS-V3.5.md#m4-6) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [018](./018-Agentic-Bias-as-Operational-and-Security-Risk.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) |
| [M4.7](../docs/CONTROLS-V3.5.md#m4-7) | [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) |
| [M4.8](../docs/CONTROLS-V3.5.md#m4-8) | [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) |
| [P1.T1.1](../docs/CONTROLS-V3.5.md#p1-t1-1) | [010](./010-Governing-the-10-Core-Types-of-AI-Agents.md) |
| [P1.T1.10](../docs/CONTROLS-V3.5.md#p1-t1-10) | [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) · [021](./021-Temporal-Attack-Profiles.md) |
| [P1.T1.2](../docs/CONTROLS-V3.5.md#p1-t1-2) | [001](./001-RAG-Poisoning-and-Context-Integrity.md) · [004](./004-Model-Serialization-and-Supply-Chain-Integrity.md) · [008](./008-AI-SAFE2-and-Global-Standards.md) · [009](./009-Web-Grounding-and-RAG-Integrity.md) · [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) |
| [P1.T1.4](../docs/CONTROLS-V3.5.md#p1-t1-4) | [002](./002-Non-Human-Identity-Sprawl-and-Governance.md) |
| [P1.T1.5](../docs/CONTROLS-V3.5.md#p1-t1-5) | [001](./001-RAG-Poisoning-and-Context-Integrity.md) · [005](./005-Indirect-Prompt-Injection-via-Memory-MINJA.md) · [008](./008-AI-SAFE2-and-Global-Standards.md) · [009](./009-Web-Grounding-and-RAG-Integrity.md) · [010](./010-Governing-the-10-Core-Types-of-AI-Agents.md) · [013](./013-The-7-Layer-Reference-Architecture.md) |
| [P1.T2.1](../docs/CONTROLS-V3.5.md#p1-t2-1) | [003](./003-Swarm-Consensus-and-Cascading-Failure.md) · [006](./006-Runtime-Isolation-and-the-Glass-Box.md) · [009](./009-Web-Grounding-and-RAG-Integrity.md) · [010](./010-Governing-the-10-Core-Types-of-AI-Agents.md) |
| [P1.T2.2](../docs/CONTROLS-V3.5.md#p1-t2-2) | [002](./002-Non-Human-Identity-Sprawl-and-Governance.md) · [009](./009-Web-Grounding-and-RAG-Integrity.md) · [011](./011-The-Kill-Switch-and-Emergency-Shutdown.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) · [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) |
| [P1.T2.3](../docs/CONTROLS-V3.5.md#p1-t2-3) | [009](./009-Web-Grounding-and-RAG-Integrity.md) |
| [P1.T2.5](../docs/CONTROLS-V3.5.md#p1-t2-5) | [009](./009-Web-Grounding-and-RAG-Integrity.md) |
| [P2.T3.1](../docs/CONTROLS-V3.5.md#p2-t3-1) | [008](./008-AI-SAFE2-and-Global-Standards.md) · [017](./017-NHI-and-Orchestration-for-Boards-and-Regulators.md) |
| [P2.T3.10](../docs/CONTROLS-V3.5.md#p2-t3-10) | [019](./019-Protocol-Layer-Supply-Chain-Risks.md) |
| [P2.T3.7](../docs/CONTROLS-V3.5.md#p2-t3-7) | [009](./009-Web-Grounding-and-RAG-Integrity.md) |
| [P2.T4.1](../docs/CONTROLS-V3.5.md#p2-t4-1) | [010](./010-Governing-the-10-Core-Types-of-AI-Agents.md) |
| [P2.T4.4](../docs/CONTROLS-V3.5.md#p2-t4-4) | [077](./077-Source-Rights-and-Downstream-Policy-Separation.md) |
| [P3.T5.1](../docs/CONTROLS-V3.5.md#p3-t5-1) | [010](./010-Governing-the-10-Core-Types-of-AI-Agents.md) · [011](./011-The-Kill-Switch-and-Emergency-Shutdown.md) |
| [P3.T5.2](../docs/CONTROLS-V3.5.md#p3-t5-2) | [009](./009-Web-Grounding-and-RAG-Integrity.md) |
| [P3.T5.7](../docs/CONTROLS-V3.5.md#p3-t5-7) | [010](./010-Governing-the-10-Core-Types-of-AI-Agents.md) · [011](./011-The-Kill-Switch-and-Emergency-Shutdown.md) · [013](./013-The-7-Layer-Reference-Architecture.md) |
| [P4.T7.1](../docs/CONTROLS-V3.5.md#p4-t7-1) | [008](./008-AI-SAFE2-and-Global-Standards.md) · [013](./013-The-7-Layer-Reference-Architecture.md) |
| [P4.T7.10](../docs/CONTROLS-V3.5.md#p4-t7-10) | [043](./043-Behavior-Disclosure-Contestability-and-Remedy.md) · [070](./070-Affected-Party-and-Worker-Participation.md) |
| [P4.T7.7](../docs/CONTROLS-V3.5.md#p4-t7-7) | [011](./011-The-Kill-Switch-and-Emergency-Shutdown.md) |
| [P4.T8.8](../docs/CONTROLS-V3.5.md#p4-t8-8) | [009](./009-Web-Grounding-and-RAG-Integrity.md) |
| [P5.T10.1](../docs/CONTROLS-V3.5.md#p5-t10-1) | [074](./074-Proportional-Implementation-and-Repair-Guidance.md) |
| [S1.3](../docs/CONTROLS-V3.5.md#s1-3) | [036](./036-Inter-Agent-Artifact-Isolation.md) · [082](./082-Delayed-Influence-and-Action-Provenance.md) |
| [S1.4](../docs/CONTROLS-V3.5.md#s1-4) | [021](./021-Temporal-Attack-Profiles.md) · [039](./039-Multimodal-Inputs-and-Generated-Outputs.md) |
| [S1.5](../docs/CONTROLS-V3.5.md#s1-5) | [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) · [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) · [037](./037-Memory-Admission-and-Recovery.md) · [063](./063-Outcome-Aware-Memory-and-Correction-Precedence.md) |
| [S1.6](../docs/CONTROLS-V3.5.md#s1-6) | [021](./021-Temporal-Attack-Profiles.md) · [022](./022-Cognitive-Surface-and-Memory-Drift.md) |
| [S1.7](../docs/CONTROLS-V3.5.md#s1-7) | [020](./020-Agentic-Ransomware-and-Malicious-Operators.md) |
| [S1.8](../docs/CONTROLS-V3.5.md#s1-8) | [026](./026-Pre-Trust-Initialization-Boundaries.md) |

## Repository Navigation

[Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/) | [NEXUS](../NEXUS/) | [Examples](../examples/) | [Challenge Lab](../challenges/)
