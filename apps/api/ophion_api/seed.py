from __future__ import annotations

import json
import sqlite3

from .utils import now_iso

CREATED_BY = "seed-author"
PUBLISHED_BY = "seed-reviewer"

SPECIALIZATIONS = [
    {
        "id": "spec-pentest",
        "slug": "penetration-testing",
        "name": "Penetration Testing",
        "short_name": "PT",
        "tagline": "Think like an adversary. Prove what is exploitable.",
        "description": "Reconnaissance, exploitation, privilege escalation, and defensible reporting across real-world attack surfaces. Built for practitioners who must show their work, not just their answers.",
        "icon": "Crosshair",
        "accent": "#fb923c",
        "order_index": 1,
    },
    {
        "id": "spec-blue-team",
        "slug": "blue-team-soc",
        "name": "Blue Team / SOC",
        "short_name": "SOC",
        "tagline": "Detect earlier. Triage sharper. Contain faster.",
        "description": "Threat detection, alert triage, log analysis, and incident response. Practice turning noisy telemetry into defensible decisions under time pressure.",
        "icon": "Radar",
        "accent": "#22d3ee",
        "order_index": 2,
    },
    {
        "id": "spec-ot",
        "slug": "industrial-ot-security",
        "name": "Industrial / OT Security",
        "short_name": "OT",
        "tagline": "Protect the systems that run the physical world.",
        "description": "Operational technology fundamentals, industrial protocols, segmentation, and safe incident handling for environments where availability is safety-critical.",
        "icon": "Factory",
        "accent": "#facc15",
        "order_index": 3,
    },
    {
        "id": "spec-cloud",
        "slug": "cloud-security",
        "name": "Cloud Security",
        "short_name": "CLOUD",
        "tagline": "Identity is the perimeter. Configuration is the evidence.",
        "description": "Cloud identity, permissions, workload security, storage exposure, and detection across modern multi-account environments.",
        "icon": "CloudCog",
        "accent": "#38bdf8",
        "order_index": 4,
    },
    {
        "id": "spec-dfir",
        "slug": "digital-forensics-ir",
        "name": "Digital Forensics and Incident Response",
        "short_name": "DFIR",
        "tagline": "Reconstruct what happened. Contain what comes next.",
        "description": "Evidence handling, timeline reconstruction, host and network forensics, and structured incident response for contested environments.",
        "icon": "Fingerprint",
        "accent": "#a78bfa",
        "order_index": 5,
    },
    {
        "id": "spec-appsec",
        "slug": "application-security",
        "name": "Application Security",
        "short_name": "APPSEC",
        "tagline": "Find the flaw before it ships. Prove the fix.",
        "description": "Secure design review, application threat modeling, vulnerability validation, exploit reasoning, and remediation verification for web and API systems.",
        "icon": "Code2",
        "accent": "#34d399",
        "order_index": 6,
    },
    {
        "id": "spec-malware",
        "slug": "malware-analysis",
        "name": "Malware Analysis",
        "short_name": "MAL",
        "tagline": "Understand the sample. Extract the behavior.",
        "description": "Static and dynamic malware triage, behavioral indicators, unpacking concepts, and safe reporting in isolated analysis environments.",
        "icon": "Bug",
        "accent": "#f472b6",
        "order_index": 7,
    },
    {
        "id": "spec-grc",
        "slug": "grc-security-auditing",
        "name": "GRC and Security Auditing",
        "short_name": "GRC",
        "tagline": "Turn controls into evidence. Turn evidence into trust.",
        "description": "Governance, risk, compliance, control testing, audit evidence, and practical communication for security assurance programmes.",
        "icon": "ClipboardCheck",
        "accent": "#fde047",
        "order_index": 8,
    },
]

SKILLS = [
    ("skill-pt-recon", "spec-pentest", "recon-and-enumeration", "Reconnaissance & Enumeration", "Map an attack surface from scoped evidence and distinguish signal from noise."),
    ("skill-pt-exploit", "spec-pentest", "exploitation-and-validation", "Exploitation & Validation", "Validate a suspected weakness with minimal, reproducible proof."),
    ("skill-soc-triage", "spec-blue-team", "alert-triage", "Alert Triage", "Prioritize alerts using evidence, context, and business impact."),
    ("skill-soc-detect", "spec-blue-team", "detection-engineering", "Detection & Telemetry", "Reason about log sources, detection gaps, and high-signal rules."),
    ("skill-ot-protocols", "spec-ot", "ot-protocols", "Industrial Protocols", "Understand Modbus/TCP and industrial network behaviors safely."),
    ("skill-ot-segmentation", "spec-ot", "ot-segmentation", "OT Segmentation & Resilience", "Apply segmentation and availability-first controls to OT environments."),
    ("skill-cloud-iam", "spec-cloud", "cloud-iam", "Cloud Identity & Permissions", "Reason about least privilege, roles, and workload identities."),
    ("skill-cloud-config", "spec-cloud", "cloud-configuration", "Cloud Configuration Review", "Identify risky storage, network, and workload configurations."),
    ("skill-dfir-timeline", "spec-dfir", "timeline-reconstruction", "Timeline Reconstruction", "Build a defensible sequence of events from host and log evidence."),
    ("skill-dfir-containment", "spec-dfir", "containment-and-response", "Containment & Response", "Choose proportionate containment actions while preserving evidence."),
    ("skill-appsec-authz", "spec-appsec", "authorization-testing", "Authorization Testing", "Spot broken object and function-level authorization in APIs."),
    ("skill-appsec-remediation", "spec-appsec", "remediation-verification", "Remediation Verification", "Propose and verify fixes that address root cause, not symptoms."),
    ("skill-mal-static", "spec-malware", "static-triage", "Static Triage", "Extract indicators and hypotheses from a sample without executing it."),
    ("skill-mal-behavior", "spec-malware", "behavioral-analysis", "Behavioral Analysis", "Describe likely behavior and limitations of safe detonation evidence."),
    ("skill-grc-controls", "spec-grc", "control-testing", "Control Testing", "Map control objectives to observable evidence and test procedures."),
    ("skill-grc-evidence", "spec-grc", "audit-evidence", "Audit Evidence & Reporting", "Write clear findings and evidence requests that withstand review."),
]

CAREER_PATHS = [
    ("path-pentest", "spec-pentest", "penetration-tester", "Penetration Tester", "Foundation", "Learn to scope, test, validate, and report real weaknesses with evidence a client can act on.",
     [
         {"title": "Scope and Recon", "focus": "Rules of engagement, asset inventories, and passive/active enumeration.", "outcome": "Produce a scoped target map and test plan."},
         {"title": "Validate the Weakness", "focus": "Controlled exploitation, proof capture, and false-positive elimination.", "outcome": "Submit reproducible validation evidence."},
         {"title": "Report and Retest", "focus": "Business impact, prioritization, remediation guidance, and retest criteria.", "outcome": "Deliver a decision-ready finding and verify the fix."},
     ]),
    ("path-soc", "spec-blue-team", "soc-analyst", "SOC Analyst", "Foundation", "Build the triage instincts and evidence discipline required for modern security operations.",
     [
         {"title": "Telemetry Foundations", "focus": "Log sources, identity events, endpoint signals, and network context.", "outcome": "Explain what each source can and cannot prove."},
         {"title": "Alert Triage", "focus": "Severity, enrichment, scoping, and false-positive reasoning.", "outcome": "Triage an alert with a documented decision."},
         {"title": "Detection and Handoff", "focus": "Detection gaps, containment coordination, and clean shift handovers.", "outcome": "Write a concise incident handoff and detection improvement."},
     ]),
    ("path-ot", "spec-ot", "ot-security-analyst", "OT Security Analyst", "Foundation", "Learn to assess and protect industrial environments without breaking availability.",
     [
         {"title": "OT Fundamentals", "focus": "Purdue model, industrial protocols, and safety constraints.", "outcome": "Map an OT zone and its critical dependencies."},
         {"title": "Passive Visibility", "focus": "Safe discovery, network baselines, and anomaly detection.", "outcome": "Interpret a protocol capture without active disruption."},
         {"title": "Defensible Segmentation", "focus": "Conduits, remote access, and availability-first response.", "outcome": "Propose a segmented architecture with verification steps."},
     ]),
    ("path-cloud", "spec-cloud", "cloud-security-engineer", "Cloud Security Engineer", "Intermediate", "Develop practical cloud identity and configuration judgement for multi-account environments.",
     [
         {"title": "Identity and Trust", "focus": "IAM roles, workload identity, federation, and privilege paths.", "outcome": "Identify an over-permissive trust path."},
         {"title": "Configuration Review", "focus": "Storage exposure, network boundaries, logging, and key management.", "outcome": "Produce a prioritized configuration finding."},
         {"title": "Detection and Guardrails", "focus": "Audit logging, posture checks, and preventive controls.", "outcome": "Design a guardrail with measurable evidence."},
     ]),
    ("path-dfir", "spec-dfir", "dfir-analyst", "DFIR Analyst", "Intermediate", "Reconstruct incidents from incomplete evidence and make proportionate response decisions.",
     [
         {"title": "Evidence Handling", "focus": "Chain of custody, volatile data, and scoping.", "outcome": "Create a defensible evidence log."},
         {"title": "Timeline and Pivot", "focus": "Host, identity, and network correlation.", "outcome": "Build a validated incident timeline."},
         {"title": "Containment and Reporting", "focus": "Containment trade-offs, eradication, and lessons learned.", "outcome": "Write an incident summary with decisions and gaps."},
     ]),
    ("path-appsec", "spec-appsec", "application-security-engineer", "Application Security Engineer", "Intermediate", "Find and fix application weaknesses using evidence-based validation and secure design.",
     [
         {"title": "Threat Modeling", "focus": "Trust boundaries, assets, abuse cases, and design controls.", "outcome": "Produce a focused threat model."},
         {"title": "Validation", "focus": "Authorization, input, session, and business-logic testing.", "outcome": "Validate a flaw with minimal reproducible evidence."},
         {"title": "Remediation", "focus": "Root-cause fixes, regression tests, and secure defaults.", "outcome": "Verify a fix with a retest plan."},
     ]),
    ("path-malware", "spec-malware", "malware-analyst", "Malware Analyst", "Advanced", "Safely characterize malicious samples and communicate actionable behavior.",
     [
         {"title": "Safe Lab Discipline", "focus": "Isolation, snapshots, evidence integrity, and handling rules.", "outcome": "Prepare an analysis plan that protects the environment."},
         {"title": "Static Triage", "focus": "Headers, strings, imports, hashes, and packing indicators.", "outcome": "Produce a static indicator report."},
         {"title": "Behavior and Detection", "focus": "Observed behavior, ATT&CK mapping, and detection opportunities.", "outcome": "Turn analysis into detections and containment guidance."},
     ]),
    ("path-grc", "spec-grc", "security-auditor", "Security Auditor", "Foundation", "Connect control objectives to real evidence and clear, defensible findings.",
     [
         {"title": "Risk and Controls", "focus": "Control objectives, design vs operation, and risk language.", "outcome": "Map a control objective to test steps."},
         {"title": "Evidence Collection", "focus": "Sampling, sufficiency, traceability, and custody.", "outcome": "Assemble an audit-ready evidence pack."},
         {"title": "Reporting and Follow-up", "focus": "Findings, root cause, management responses, and retest.", "outcome": "Write a finding that supports a decision."},
     ]),
]

CHALLENGES = [
    {
        "id": "ch-pentest-pivot", "slug": "scoped-web-to-internal-pivot",
        "title": "Scoped Web-to-Internal Pivot", "specialization_id": "spec-pentest", "difficulty": "intermediate",
        "summary": "Validate a suspected authentication flaw in a scoped web application, then document a safe pivot hypothesis without exceeding the rules of engagement.",
        "description": "You are engaged to assess a staging-like training range with three exposed services. The client wants proof of exploitability, business impact, and a retest plan. In this internal alpha, the range is not provisioned; you can prepare a structured evidence submission and complete the associated knowledge assessment.",
        "estimated_minutes": 60, "lab_requirement": "Web application target and Kali workspace (cyber range infrastructure not connected in alpha)",
        "objectives": ["Map exposed services within scope", "Validate one authentication weakness with minimal proof", "Document impact and proposed remediation"],
        "evidence_requirements": ["Scoped request/response excerpt", "Reproduction steps", "Impact statement", "Remediation and retest criteria"],
        "skills": ["skill-pt-recon", "skill-pt-exploit"],
    },
    {
        "id": "ch-soc-triage", "slug": "suspicious-powershell-triage",
        "title": "Suspicious PowerShell Triage", "specialization_id": "spec-blue-team", "difficulty": "foundation",
        "summary": "Triage a high-volume alert showing encoded PowerShell execution on an engineering workstation and decide the next response action.",
        "description": "A SIEM rule fires for encoded PowerShell spawned by a document reader. Determine what evidence you need, what could be benign, and what containment action is proportionate. The lab telemetry is unavailable in this internal alpha; prepare your structured analysis and complete the knowledge check.",
        "estimated_minutes": 35, "lab_requirement": "SOC telemetry workbench (cyber range infrastructure not connected in alpha)",
        "objectives": ["Identify the minimum evidence needed", "Form a defensible triage decision", "Document next actions and detection improvements"],
        "evidence_requirements": ["Triage decision", "Evidence log references", "Containment reasoning", "One detection improvement"],
        "skills": ["skill-soc-triage", "skill-soc-detect"],
    },
    {
        "id": "ch-ot-anomaly", "slug": "modbus-segment-anomaly",
        "title": "Modbus Segment Anomaly Investigation", "specialization_id": "spec-ot", "difficulty": "intermediate",
        "summary": "A passive sensor reports unexpected Modbus/TCP function codes across a production segmentation boundary. Investigate without active disruption.",
        "description": "Availability is safety. Use passive evidence to reason about what happened, which conduits exist, and what immediate action is safe. OT simulation labs are not connected in this alpha; submit your structured analysis and complete the knowledge check.",
        "estimated_minutes": 45, "lab_requirement": "OT/SCADA simulation network (cyber range infrastructure not connected in alpha)",
        "objectives": ["Interpret the passive protocol evidence", "Assess segmentation and safety impact", "Recommend a safe investigation path"],
        "evidence_requirements": ["Protocol observations", "Segment impact assessment", "Safe next steps"],
        "skills": ["skill-ot-protocols", "skill-ot-segmentation"],
    },
    {
        "id": "ch-cloud-iam", "slug": "over-permissive-workload-identity",
        "title": "Over-Permissive Workload Identity Review", "specialization_id": "spec-cloud", "difficulty": "intermediate",
        "summary": "Review a workload identity configuration that appears able to read secrets across multiple projects and propose a least-privilege correction.",
        "description": "Given a described trust policy and role binding, identify the dangerous trust path and explain the remediation. Cloud simulation labs are not connected in this alpha; submit evidence and complete the knowledge check.",
        "estimated_minutes": 40, "lab_requirement": "Cloud security simulation sandbox (cyber range infrastructure not connected in alpha)",
        "objectives": ["Identify the over-permissive permission path", "Explain blast radius", "Propose least-privilege remediation"],
        "evidence_requirements": ["Policy analysis", "Privilege path explanation", "Remediation proposal"],
        "skills": ["skill-cloud-iam", "skill-cloud-config"],
    },
    {
        "id": "ch-dfir-timeline", "slug": "ransomware-timeline-reconstruction",
        "title": "Ransomware Timeline Reconstruction", "specialization_id": "spec-dfir", "difficulty": "advanced",
        "summary": "Reconstruct a defensible initial-access and impact timeline from incomplete identity, endpoint, and file-share evidence.",
        "description": "Correlate conflicting timestamps and identify evidence gaps before containment. DFIR workbench labs are not connected in this alpha; prepare your timeline and complete the knowledge check.",
        "estimated_minutes": 70, "lab_requirement": "DFIR analysis workbench (cyber range infrastructure not connected in alpha)",
        "objectives": ["Build an evidence-based timeline", "Distinguish confirmed vs inferred events", "Prioritize containment and preservation actions"],
        "evidence_requirements": ["Timeline table", "Evidence gaps", "Containment decision"],
        "skills": ["skill-dfir-timeline", "skill-dfir-containment"],
    },
    {
        "id": "ch-appsec-idor", "slug": "broken-object-authorization-api",
        "title": "Broken Object Authorization in a REST API", "specialization_id": "spec-appsec", "difficulty": "foundation",
        "summary": "Analyze an API scenario where a valid user can request another tenant's object identifier and determine the correct validation evidence.",
        "description": "Demonstrate your understanding of object-level authorization testing and how to avoid producing more exposure than necessary. The vulnerable application is not deployed in this alpha; submit structured evidence and complete the knowledge check.",
        "estimated_minutes": 35, "lab_requirement": "Isolated vulnerable API application (participant vulnerable apps are not authorized or deployed in alpha)",
        "objectives": ["Explain the authorization failure", "Choose minimal non-destructive validation", "Define a root-cause remediation"],
        "evidence_requirements": ["Request/response reasoning", "Validation plan", "Remediation and regression test"],
        "skills": ["skill-appsec-authz", "skill-appsec-remediation"],
    },
    {
        "id": "ch-malware-triage", "slug": "packed-sample-static-triage",
        "title": "Packed Sample Static Triage", "specialization_id": "spec-malware", "difficulty": "advanced",
        "summary": "Plan and document static triage for a packed sample without execution, focusing on indicators, limitations, and safe handling.",
        "description": "The analysis lab is unavailable in this alpha. Produce a structured triage plan and complete the knowledge assessment; do not handle or execute real malware.",
        "estimated_minutes": 55, "lab_requirement": "Isolated malware analysis workbench (not connected in alpha)",
        "objectives": ["Define a safe handling plan", "Identify static triage indicators", "State analysis limitations and next steps"],
        "evidence_requirements": ["Static indicator table", "Handling plan", "Limitations statement"],
        "skills": ["skill-mal-static", "skill-mal-behavior"],
    },
    {
        "id": "ch-grc-access-review", "slug": "access-review-evidence-pack",
        "title": "Access Review Evidence Pack", "specialization_id": "spec-grc", "difficulty": "foundation",
        "summary": "Design an access review sample, document sufficiency, and write a finding for three stale privileged accounts.",
        "description": "Show how to connect control objectives to observations and a management-actionable finding. No lab infrastructure is required for this governance exercise; submit evidence and complete the knowledge check.",
        "estimated_minutes": 40, "lab_requirement": "No lab required; document review only",
        "objectives": ["Define the control test and sample", "Document sufficiency and traceability", "Write a clear finding and management response request"],
        "evidence_requirements": ["Control test matrix", "Evidence sufficiency notes", "Draft finding"],
        "skills": ["skill-grc-controls", "skill-grc-evidence"],
    },
]

ASSESSMENTS = [
    {
        "id": "as-pentest", "slug": "penetration-testing-foundations", "title": "Penetration Testing Foundations",
        "specialization_id": "spec-pentest", "difficulty": "foundation",
        "summary": "Validate your judgement on scoping, evidence quality, and responsible validation.",
        "description": "A three-question knowledge check covering reconnaissance, validation discipline, and reporting. Questions are scored server-side and mapped to skills.",
        "duration_minutes": 15,
        "questions": [
            ("During a scoped web assessment, you suspect a stored XSS issue. Which action best demonstrates disciplined validation?", [
                "Exploit it immediately against every admin account you can find.",
                "Capture a minimal, scoped proof in your own test account and document reproduction and impact.",
                "Report it as critical without testing because XSS is usually high risk.",
                "Ignore it because no alert fired in the SIEM.",
            ], 1, "skill-pt-exploit", "Minimal, scoped, reproducible proof is the standard."),
            ("What is the primary purpose of reconnaissance within a penetration test?", [
                "To collect as many credentials as possible regardless of scope.",
                "To map the in-scope attack surface and inform a prioritized test plan.",
                "To prove the client's defenses are useless.",
                "To replace the need for written authorization.",
            ], 1, "skill-pt-recon", "Recon maps the in-scope surface and supports planning."),
            ("Which remediation statement is most useful to a client?", [
                "Fix the bug.",
                "The application is insecure and should be rewritten.",
                "Enforce object-level authorization on the API and add a regression test with a second tenant.",
                "No action is required because exploitation requires authentication.",
            ], 2, "skill-pt-exploit", "Specific, root-cause remediation with verification guidance is actionable."),
        ],
    },
    {
        "id": "as-soc", "slug": "soc-triage-foundations", "title": "SOC Triage Foundations",
        "specialization_id": "spec-blue-team", "difficulty": "foundation",
        "summary": "Test practical judgement on alert triage, enrichment, and detection thinking.",
        "description": "A three-question knowledge check covering triage, context, and detection improvements.",
        "duration_minutes": 15,
        "questions": [
            ("An alert fires for encoded PowerShell spawned by a document reader. What is the most important next step?", [
                "Close the alert as a false positive because PowerShell is a built-in tool.",
                "Immediately isolate every workstation in the company.",
                "Enrich with process lineage, user context, and any child processes or network activity before deciding.",
                "Delete the document from the user's machine and close the alert.",
            ], 2, "skill-soc-triage", "Context and scoping drive a defensible triage decision."),
            ("Why is an allowlisted administrative tool still relevant in detection?", [
                "It can never be used maliciously if signed.",
                "Attackers may abuse trusted tools, so behavior and context matter.",
                "Only alerts from unknown binaries matter.",
                "Detection should rely on tool names rather than process behavior.",
            ], 1, "skill-soc-detect", "Living-off-the-land behavior means context is essential."),
            ("Which note is best for a shift handoff?", [
                "Alert looked bad, please check.",
                "Closed - user clicked it.",
                "Confirmed encoded PowerShell from WINWORD for user j.doe at 14:02 UTC; child process attempted outbound connection to blocked IP; endpoint isolated; evidence preserved; detection rule candidate attached.",
                "Same as last week, ask Alex.",
            ], 2, "skill-soc-triage", "A strong handoff records decision, evidence, action, and follow-up."),
        ],
    },
    {
        "id": "as-ot", "slug": "industrial-ot-security-foundations", "title": "Industrial / OT Security Foundations",
        "specialization_id": "spec-ot", "difficulty": "foundation",
        "summary": "Validate safe reasoning about industrial networks, segmentation, and availability.",
        "description": "A three-question knowledge check covering OT priorities, passive visibility, and safe response.",
        "duration_minutes": 15,
        "questions": [
            ("What is the first priority when responding to a suspected compromise of a production OT environment?", [
                "Run an aggressive network scan from the corporate IT network.",
                "Protect safety and availability while preserving evidence and consulting operations.",
                "Reboot all PLCs immediately.",
                "Disable all logging to reduce load.",
            ], 1, "skill-ot-segmentation", "Safety and availability come first in OT response."),
            ("Why is a passive network sensor often preferred for OT visibility?", [
                "It cannot observe protocol traffic.",
                "It avoids introducing active traffic or disruption that could affect industrial processes.",
                "It replaces the need for asset owners.",
                "It automatically fixes vulnerable PLCs.",
            ], 1, "skill-ot-protocols", "Passive monitoring reduces operational risk."),
            ("A Modbus/TCP write function appears from a non-engineering subnet. What is the best immediate action?", [
                "Block the host at the firewall without any investigation.",
                "Confirm whether the traffic reaches a safety-critical control path and coordinate with OT operations for safe containment.",
                "Ignore it because Modbus is unauthenticated by design.",
                "Publicly scan the affected PLC to verify.",
            ], 1, "skill-ot-segmentation", "Assess safety/process impact and coordinate safe containment."),
        ],
    },
    {
        "id": "as-cloud", "slug": "cloud-security-foundations", "title": "Cloud Security Foundations",
        "specialization_id": "spec-cloud", "difficulty": "intermediate",
        "summary": "Test cloud identity, trust, and configuration judgment.",
        "description": "A three-question knowledge check on least privilege, workload identity, and configuration review.",
        "duration_minutes": 15,
        "questions": [
            ("A workload identity has `roles/storage.admin` at the project level but only needs to read one bucket. What is the best improvement?", [
                "Leave it because it works.",
                "Grant a narrowly scoped bucket-level permission and remove the broad project role.",
                "Create a static key for the workload and store it in the repo.",
                "Disable logging to reduce noise.",
            ], 1, "skill-cloud-iam", "Least privilege means scoping permissions to the required resource."),
            ("Which configuration is most concerning for a public-facing cloud storage bucket?", [
                "Versioning enabled.",
                "Uniform bucket-level access enabled with public access blocked.",
                "Public read permission combined with an unintended list of backups.",
                "Access logging enabled.",
            ], 2, "skill-cloud-config", "Public read on sensitive backups is a high-impact exposure."),
            ("Why is a trust policy that allows any principal in the account to assume a privileged role risky?", [
                "All account principals are always trusted by policy.",
                "A compromised low-privilege workload could obtain the privileged role.",
                "Trust policies cannot be audited.",
                "It only affects billing.",
            ], 1, "skill-cloud-iam", "Over-broad trust enables privilege escalation paths."),
        ],
    },
    {
        "id": "as-dfir", "slug": "dfir-foundations", "title": "DFIR Foundations",
        "specialization_id": "spec-dfir", "difficulty": "intermediate",
        "summary": "Validate evidence handling, timeline reasoning, and containment trade-offs.",
        "description": "A three-question knowledge check on forensic discipline and incident decision-making.",
        "duration_minutes": 15,
        "questions": [
            ("Two evidence sources show timestamps differing by one hour. What should you do?", [
                "Pick the timestamp that sounds most likely.",
                "Document time sources/time zones, preserve both, and resolve discrepancies before drawing conclusions.",
                "Edit one log to match the other.",
                "Ignore all timestamps.",
            ], 1, "skill-dfir-timeline", "Time provenance must be documented and reconciled."),
            ("What is a key risk of immediately wiping a compromised laptop?", [
                "It may destroy evidence and fail to identify scope or root cause.",
                "It always prevents the attacker from returning.",
                "It makes reporting shorter.",
                "It has no operational impact.",
            ], 0, "skill-dfir-containment", "Wiping can destroy critical evidence and hide scope."),
            ("Which statement is most defensible in an incident timeline?", [
                "The attacker definitely used phishing.",
                "At 09:14 UTC the identity provider logged a successful MFA challenge for user x from IP y; initial access method is not yet confirmed.",
                "Everything was normal.",
                "The malware came from a known APT group.",
            ], 1, "skill-dfir-timeline", "Separate observed facts from unconfirmed inference."),
        ],
    },
    {
        "id": "as-appsec", "slug": "application-security-foundations", "title": "Application Security Foundations",
        "specialization_id": "spec-appsec", "difficulty": "foundation",
        "summary": "Validate reasoning about authorization testing, evidence, and remediation.",
        "description": "A three-question knowledge check on object authorization, testing scope, and root-cause fixes.",
        "duration_minutes": 15,
        "questions": [
            ("A GET /orders/{id} endpoint requires authentication but does not verify ownership. Which control is missing?", [
                "Authentication.",
                "Object-level authorization.",
                "Transport encryption.",
                "Rate limiting only.",
            ], 1, "skill-appsec-authz", "Authenticated users must still be authorized for each object."),
            ("What is the best validation approach for a suspected IDOR in a training environment?", [
                "Enumerate every real customer's data.",
                "Use controlled synthetic accounts/objects to show cross-tenant access with minimal data exposure.",
                "Modify the production database.",
                "Report it without evidence.",
            ], 1, "skill-appsec-authz", "Use minimal, authorized proof and synthetic data."),
            ("Which remediation most directly addresses missing object authorization?", [
                "Require a POST instead of GET.",
                "Centralize object-level authorization checks on every access path and add cross-tenant regression tests.",
                "Obfuscate object identifiers only.",
                "Add a CAPTCHA.",
            ], 1, "skill-appsec-remediation", "Security must be enforced server-side; IDs alone are not authorization."),
        ],
    },
    {
        "id": "as-malware", "slug": "malware-analysis-foundations", "title": "Malware Analysis Foundations",
        "specialization_id": "spec-malware", "difficulty": "advanced",
        "summary": "Test safe triage discipline and behavioral reasoning.",
        "description": "A three-question knowledge check on isolation, static indicators, and analysis limitations.",
        "duration_minutes": 15,
        "questions": [
            ("What should happen before executing a suspicious sample for analysis?", [
                "Run it on the analyst's daily workstation.",
                "Prepare an isolated, disposable analysis environment with controlled network and evidence capture.",
                "Upload it to a public service without checking policy.",
                "Disable all logging to avoid noise.",
            ], 1, "skill-mal-static", "Isolation and evidence capture are prerequisites."),
            ("A sample has high entropy and very few readable strings. What is a reasonable preliminary conclusion?", [
                "It is definitely harmless.",
                "It may be packed or encrypted; further static and controlled dynamic analysis is needed.",
                "It cannot contain malicious code.",
                "It is a text document.",
            ], 1, "skill-mal-behavior", "Entropy suggests packing/encryption but is not proof."),
            ("Why is it important to state limitations in a malware analysis report?", [
                "It makes the report longer.",
                "It prevents overstating confidence where anti-analysis or limited evidence exists.",
                "It hides mistakes.",
                "It removes the need for indicators.",
            ], 1, "skill-mal-behavior", "Confidence and gaps must be stated for decision-makers."),
        ],
    },
    {
        "id": "as-grc", "slug": "grc-auditing-foundations", "title": "GRC & Security Auditing Foundations",
        "specialization_id": "spec-grc", "difficulty": "foundation",
        "summary": "Test control testing, evidence quality, and finding-writing judgement.",
        "description": "A three-question knowledge check on control objectives, evidence sufficiency, and findings.",
        "duration_minutes": 15,
        "questions": [
            ("Which statement best describes a well-designed control test?", [
                "Ask the control owner whether the control works.",
                "Define the control objective, select sufficient evidence, test operation, and document the conclusion.",
                "Review only screenshots from last year.",
                "Assume the control works because it is documented.",
            ], 1, "skill-grc-controls", "A test links objective, evidence, operation, and conclusion."),
            ("You find three stale privileged accounts in a sample of twenty. What is the strongest next step?", [
                "Ignore them because the sample is small.",
                "Document the exceptions, assess root cause and scope, and request management remediation and retest criteria.",
                "Delete the accounts yourself without authorization.",
                "Change the control wording to allow stale accounts.",
            ], 1, "skill-grc-evidence", "Findings need evidence, scope, root cause, and remediation path."),
            ("What makes audit evidence sufficient?", [
                "It is colorful.",
                "It is relevant, reliable, traceable, and enough to support the conclusion.",
                "It comes only from the control owner's verbal statement.",
                "It is newer than all other evidence regardless of relevance.",
            ], 1, "skill-grc-controls", "Sufficiency requires relevance, reliability, traceability, and quantity."),
        ],
    },
]

LAB_ENVIRONMENTS = [
    ("lab-web-range", "web-application-range", "Web Application Range", "web_app", "spec-appsec", 2, 4096, 20, "Isolated per-attempt microVM/dedicated-VM network with Session Gateway-only access."),
    ("lab-kali", "kali-workspace", "Kali Analyst Workspace", "workspace_vm", "spec-pentest", 2, 4096, 16, "Pinned Kali workspace component in the same per-attempt lab instance; no direct target exposure."),
    ("lab-soc", "soc-telemetry-workbench", "SOC Telemetry Workbench", "telemetry_workbench", "spec-blue-team", 2, 4096, 20, "Synthetic telemetry and case notes in an isolated exercise network."),
    ("lab-ot", "ot-scada-simulator", "OT/SCADA Simulation Network", "ot_simulator", "spec-ot", 4, 8192, 40, "Fully simulated PLC/RTU/historian network; never connected to physical or production OT."),
    ("lab-cloud", "cloud-security-sandbox", "Cloud Security Sandbox", "cloud_simulator", "spec-cloud", 2, 4096, 20, "Simulated cloud control plane/storage/IAM with no real provider credentials."),
    ("lab-dfir", "dfir-analysis-workbench", "DFIR Analysis Workbench", "forensics_workbench", "spec-dfir", 2, 4096, 30, "Isolated forensic workstation with synthetic evidence bundle and preserved chain of custody."),
]


def seed_catalog(conn: sqlite3.Connection) -> bool:
    """Seed internal-alpha catalogue content once. Returns True if inserted."""
    existing = conn.execute("SELECT COUNT(*) AS count FROM specializations").fetchone()["count"]
    if existing:
        return False
    ts = now_iso()
    for spec in SPECIALIZATIONS:
        conn.execute(
            """
            INSERT INTO specializations (id, slug, name, short_name, tagline, description, icon, accent, order_index, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (spec["id"], spec["slug"], spec["name"], spec["short_name"], spec["tagline"], spec["description"], spec["icon"], spec["accent"], spec["order_index"], ts),
        )
    for skill_id, spec_id, slug, name, desc in SKILLS:
        conn.execute(
            "INSERT INTO skills (id, specialization_id, slug, name, description, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (skill_id, spec_id, slug, name, desc, ts),
        )
    for path_id, spec_id, slug, title, level, summary, stages in CAREER_PATHS:
        conn.execute(
            """
            INSERT INTO career_paths (id, specialization_id, slug, title, summary, description, level, duration_weeks, stages_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (path_id, spec_id, slug, title, summary, title + " career path. " + summary, level.lower(), 8 if level == "Foundation" else 12, json.dumps(stages), ts),
        )
    for ch in CHALLENGES:
        conn.execute(
            """
            INSERT INTO challenges (id, slug, title, summary, description, specialization_id, difficulty, estimated_minutes,
              lab_requirement, objectives_json, evidence_requirements_json, skills_json, status, created_by, published_by, published_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'published', ?, ?, ?, ?, ?)
            """,
            (
                ch["id"], ch["slug"], ch["title"], ch["summary"], ch["description"], ch["specialization_id"], ch["difficulty"],
                ch["estimated_minutes"], ch["lab_requirement"], json.dumps(ch["objectives"]), json.dumps(ch["evidence_requirements"]),
                json.dumps(ch["skills"]), CREATED_BY, PUBLISHED_BY, ts, ts, ts,
            ),
        )
    for assessment in ASSESSMENTS:
        conn.execute(
            """
            INSERT INTO assessments (id, slug, title, summary, description, specialization_id, difficulty, duration_minutes, passing_score,
              status, created_by, published_by, published_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 60, 'published', ?, ?, ?, ?, ?)
            """,
            (
                assessment["id"], assessment["slug"], assessment["title"], assessment["summary"], assessment["description"],
                assessment["specialization_id"], assessment["difficulty"], assessment["duration_minutes"],
                CREATED_BY, PUBLISHED_BY, ts, ts, ts,
            ),
        )
        for idx, (prompt, options, correct_index, skill_id, explanation) in enumerate(assessment["questions"]):
            conn.execute(
                """
                INSERT INTO assessment_questions (id, assessment_id, order_index, prompt, options_json, correct_index, skill_id, points, explanation)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (f"{assessment['id']}-q{idx + 1}", assessment["id"], idx + 1, prompt, json.dumps(options), correct_index, skill_id, explanation),
            )
    for lab_id, slug, name, target_class, spec_id, cpu, ram, storage, isolation in LAB_ENVIRONMENTS:
        conn.execute(
            """
            INSERT INTO lab_environments (id, slug, name, description, target_class, specialization_id, status, availability_note,
              estimated_cpu, estimated_ram_mb, estimated_storage_gb, isolation_summary, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 'planned', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lab_id, slug, name,
                f"Planned internal-alpha environment blueprint for {name}. No runtime is provisioned; launch remains disabled until cyber-range infrastructure and security gates are approved.",
                target_class, spec_id,
                "Planned only — cyber-range infrastructure and Session Gateway are not connected in this internal alpha.",
                cpu, ram, storage, isolation, CREATED_BY, ts, ts,
            ),
        )
    conn.commit()
    return True
