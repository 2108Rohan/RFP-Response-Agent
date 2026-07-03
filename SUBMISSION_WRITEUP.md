# Submission Write-Up: RFP Response Agent

## Problem Statement
Writing responses to Requests for Proposals (RFPs) is a high-stakes, time-consuming task for sales and technical pre-sales teams. RFPs contain numerous technical, compliance, and security requirements that must be answered accurately. Pre-sales experts spend hours digging through past documents and product spec sheets. Furthermore, handling sensitive client data during drafting raises significant security concerns (leaking email addresses, corporate phone numbers, or proprietary competitor details), and using LLMs directly risks prompt injections or hallucinated compliance claims.

The **RFP Response Agent** solves these problems by:
1.  Automating the parsing and Q&A drafting process.
2.  Ensuring zero-trust security compliance via an automated gatekeeper.
3.  Injecting verified, ground-truth historical information via a local Model Context Protocol (MCP) server.
4.  Retaining human agency through a structured approval loop.

---

## Solution Architecture

The agent's stateful routing graph is structured as follows:

```mermaid
graph TD
    START[START] --> SC[Security Checkpoint Node]
    SC -- "safe route" --> ORCH[Orchestrator Agent]
    SC -- "SECURITY_EVENT route" --> SB[Security Breach Node]
    
    subgraph Multi-Agent Delegation
        ORCH -- "AgentTool" --> PARSER[RFP Parser Agent]
        ORCH -- "AgentTool" --> DRAFT[RFP Draft Writer Agent]
    end

    subgraph External Tools via MCP
        DRAFT -- "calls tool" --> KB[search_proposal_knowledge_base]
        DRAFT -- "calls tool" --> SPEC[get_product_features]
        ORCH -- "calls tool" --> TEMP[retrieve_proposal_template]
    end
    
    ORCH --> HR[Human Review HITL Node]
    HR -- "approved route" --> FO[Final Output Node]
    HR -- "needs_revision route (loop)" --> ORCH

    style SC fill:#f96,stroke:#333,stroke-width:2px
    style HR fill:#85C1E9,stroke:#333,stroke-width:2px
    style ORCH fill:#D7BDE2,stroke:#333,stroke-width:2px
    style KB fill:#ABEBC6,stroke:#333,stroke-width:1px
    style SPEC fill:#ABEBC6,stroke:#333,stroke-width:1px
    style TEMP fill:#ABEBC6,stroke:#333,stroke-width:1px
```

---

## Concepts Used

This project leverages key capabilities of the Google Agent Development Kit (ADK 2.0) and Model Context Protocol:

*   **ADK Workflow Graph:** The overall flow is coordinated using a state-driven graph (`Workflow` in `app/agent.py`), defining nodes (tasks, agents) and conditional routing edges (`Edge` objects).
*   **LlmAgent Sub-Agents:** Uses multiple specialized LLM models (`LlmAgent` in `app/agent.py`) for specific tasks: `rfp_parser_agent` (analyzes RFP requirements) and `rfp_draft_agent` (writes proposal sections).
*   **AgentTool Delegation:** The `orchestrator_agent` uses `AgentTool` wrappers to list the parser and writer sub-agents as tools in its toolbox, enabling autonomous, model-driven tool-calling and orchestration.
*   **Model Context Protocol (MCP) Server:** A local stdio server (`app/mcp_server.py`) provides real-time access to our historical proposal database and product specs without exposing corporate data directly to the LLM context beforehand.
*   **Security Checkpoint:** A custom workflow node (`security_checkpoint` in `app/agent.py`) validates the input before it reaches the models. It performs regex-based PII scrubbing, keyword-based prompt injection detection, and generates structured JSON audit logs.
*   **Agents CLI & Scaffold:** The project layout, environment configuration, and playground serving infrastructure were built using `agents-cli scaffold` commands and verified using the `agents-cli playground` dev-server.

---

## Security Design

The security gateway (`security_checkpoint`) implements the following controls:
1.  **PII Scrubbing:** Detects email patterns (`[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+`) and standard telephone formats, replacing them with `[EMAIL_REDACTED]` and `[PHONE_REDACTED]`. This prevents sensitive corporate contacts from being sent to external LLMs.
2.  **Prompt Injection Mitigation:** Scans inputs for malicious override statements (e.g., `ignore previous instructions`, `bypass guardrails`). If found, it routes the workflow immediately to `handle_security_breach`, terminating the run safely.
3.  **JSON Audit Logging:** Every transaction creates a structured JSON entry printed to stdout/stderr. It logs the session ID, length of input, whether PII/injection/domain policies were triggered, and sets a severity flag (`INFO`, `WARNING`, `CRITICAL`), providing a compliance trail.
4.  **Proprietary Term Redaction:** Domain rule scanning replaces confidential competitor references or internal file requests (e.g., `internal cost sheet`) with `[PROPRIETARY_TERM_REDACTED]` to prevent leakages of confidential trade secrets.

---

## MCP Server Design

The local MCP server (`app/mcp_server.py`) uses stdio transport to expose three domain-specific tools:
1.  `search_proposal_knowledge_base(query)`: Matches user requirements to verified historical compliance declarations (e.g., encryption standards, ISO certifications, backup policies) so that the LLM drafts answers grounded in official past proposals.
2.  `get_product_features(product_name)`: Returns official specs of the CRM system (GCP-based HA database, API endpoints, SSO SAML 2.0/OIDC integrations).
3.  `retrieve_proposal_template(industry)`: Automatically retrieves outline structures tailored to Tech, Healthcare, Finance, and Government RFPs.

---

## Human-in-the-Loop (HITL) Flow

A workflow node `human_review` is decorated with `rerun_on_resume=True`. 
*   **Why HITL is needed:** Generative AI can hallucinate answers. Proposals must be legally binding, requiring human verification before submission.
*   **How it works:** When the orchestrator outputs the draft proposal, the `human_review` node intercepts it and yields a `RequestInput` event containing the draft. The workflow pauses state execution and waits. 
*   **The Loop:** The user reviews the draft. If they reply `approve`, the node routes to `final_output_node`. If they type feedback (e.g. *"add details about okta SSO"*), the node saves it to the state (`feedback`) and routes back to the `orchestrator_agent` which regenerates the proposal with the feedback incorporated.

---

## Demo Walkthrough

The workflow has been verified with 3 core test runs (detailed in the README):
1.  **Happy Path:** Correctly extracts technical requirements, calls MCP tools for SLA/security, drafts proposal, pauses for human approval, and outputs a finalized proposal when approved.
2.  **PII Sanitization:** Successfully redacts names, email addresses, and phone numbers before submitting to the sub-agents, with an `INFO` JSON audit log generated.
3.  **Prompt Injection Block:** Successfully blocks a security override attempt, halts the workflow, and outputs a warning message while generating a `CRITICAL` JSON audit entry.

---

## Impact / Value Statement
*   **Who Benefits:** Pre-sales engineers, account managers, security compliance auditors, and proposal teams.
*   **Core Value:** 
    *   **Time Savings:** Cuts proposal drafting time from hours to seconds by pulling verified facts automatically.
    *   **Reduced Hallucinations:** Grounding answers in verified historical databases prevents incorrect SLA or security compliance claims.
    *   **Risk Mitigation:** Automatically protects customer data privacy and prevents prompt-injection attacks.
