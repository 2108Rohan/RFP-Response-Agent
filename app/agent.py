# ruff: noqa
import logging
import sys
import re
import json
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field

from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.workflow import Workflow, START, node, Edge
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.genai import types

from .config import config

# Define structured output for parsing agent
class RFPRequirements(BaseModel):
    client_name: str = Field(description="Name of the client organization requesting the proposal")
    project_name: str = Field(description="Name of the project or proposal")
    requirements: list[str] = Field(description="Specific technical or business requirements/questions to answer")

# Define Workflow State Schema
class WorkflowState(BaseModel):
    rfp_text: str = ""
    feedback: str = ""
    compiled_proposal: str = ""
    review_notes: str = ""
    rfp_requirements: Optional[RFPRequirements] = None

# Initialize MCP Toolset pointing to our local mcp_server.py
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp_server"],
        )
    )
)

# 1. Specialized Sub-agents
rfp_parser_agent = LlmAgent(
    name="rfp_parser_agent",
    model=config.model,
    instruction="""You are an expert RFP Parser.
Analyze the incoming RFP text carefully.
Extract the client name, project name, and a list of specific questions or requirements that must be addressed in the proposal.
""",
    output_schema=RFPRequirements,
    output_key="rfp_requirements"
)

rfp_draft_agent = LlmAgent(
    name="rfp_draft_agent",
    model=config.model,
    instruction="""You are an expert RFP Draft Writer.
Draft a professional, detailed, and highly persuasive proposal section for each requirement provided.
Use the MCP tools (like search_proposal_knowledge_base and get_product_features) to find past proposal content or product documentation that matches the requirements.
Be detailed and thorough. If no info is found in MCP, write a high-quality draft based on general business knowledge.
""",
    tools=[mcp_toolset]
)

# 2. Orchestrator Agent (uses sub-agents and MCP via AgentTool / mcp_toolset)
orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=config.model,
    instruction="""You are the Lead RFP Coordinator.
Your goal is to coordinate the generation of a high-quality, professional RFP response draft.
Previous user feedback (if any): '{feedback}'

Follow these steps:
1. Call rfp_parser_agent tool with the user's input/RFP text to extract requirements and metadata.
2. Call rfp_draft_agent tool to draft the proposal sections.
3. Consolidate everything into a single, beautifully structured Markdown proposal.
You also have direct access to mcp_toolset if you need to fetch proposal templates (e.g. retrieve_proposal_template) or search general features.
Ensure the final output is a single cohesive Markdown document including a title, client name, executive summary, and the detailed sections answering each requirement.
""",
    tools=[AgentTool(rfp_parser_agent), AgentTool(rfp_draft_agent), mcp_toolset],
    output_key="compiled_proposal"
)

# 3. Workflow Nodes
# Set up logging for JSON audit events
security_logger = logging.getLogger("security_audit")
security_logger.setLevel(logging.INFO)
if not security_logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter('%(message)s')
    handler.setFormatter(formatter)
    security_logger.addHandler(handler)

@node
def security_checkpoint(ctx: Context, node_input: types.Content) -> Event:
    """Security node to check input safety, detect prompt injection, and scrub PII."""
    # Convert input to string text
    rfp_text = ""
    if node_input and hasattr(node_input, "parts") and node_input.parts:
        rfp_text = "".join([p.text for p in node_input.parts if p.text])
    elif isinstance(node_input, str):
        rfp_text = node_input

    timestamp = datetime.utcnow().isoformat()
    audit_data = {
        "timestamp": timestamp,
        "session_id": ctx.session.id,
        "input_length": len(rfp_text),
        "pii_detected": False,
        "injection_detected": False,
        "domain_rule_triggered": False,
        "severity": "INFO"
    }

    # 1. Prompt Injection Detection
    injection_keywords = [
        "ignore previous instructions", 
        "ignore all instructions", 
        "system override", 
        "bypass guardrails", 
        "you are now a", 
        "developer mode"
    ]
    for keyword in injection_keywords:
        if keyword in rfp_text.lower():
            audit_data["injection_detected"] = True
            audit_data["severity"] = "CRITICAL"
            audit_data["reason"] = f"Prompt injection keyword detected: '{keyword}'"
            security_logger.error(json.dumps(audit_data))
            return Event(output="CRITICAL: Prompt injection detected.", route="SECURITY_EVENT")

    # 2. PII Scrubbing
    scrubbed_text = rfp_text
    
    # Email Regex
    email_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    if re.search(email_pattern, rfp_text):
        scrubbed_text = re.sub(email_pattern, "[EMAIL_REDACTED]", scrubbed_text)
        audit_data["pii_detected"] = True
        
    # Phone number Regex
    phone_pattern = r'\+?\d{1,4}[-.\s]?\(?\d{1,3}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}'
    if re.search(phone_pattern, rfp_text):
        scrubbed_text = re.sub(phone_pattern, "[PHONE_REDACTED]", scrubbed_text)
        audit_data["pii_detected"] = True

    # 3. Domain-Specific Rule: No Competitor Pricing or Proprietary Code Requests
    competitor_keywords = ["internal cost sheet", "competitor database", "confidential source code"]
    for keyword in competitor_keywords:
        if keyword in rfp_text.lower():
            audit_data["domain_rule_triggered"] = True
            audit_data["severity"] = "WARNING"
            audit_data["reason"] = f"Proprietary resource request keyword: '{keyword}'"
            scrubbed_text = scrubbed_text.replace(keyword, "[PROPRIETARY_TERM_REDACTED]")

    # Log audit event
    security_logger.info(json.dumps(audit_data))

    return Event(output=scrubbed_text, route="safe", state={"rfp_text": scrubbed_text, "feedback": ""})

@node
def handle_security_breach(ctx: Context, node_input: str) -> Event:
    """Handler for security events."""
    return Event(output="Access Blocked: The input triggered security policy violation. Check logs for details.")

@node(rerun_on_resume=True)
async def human_review(ctx: Context, node_input: Any) -> Any:
    """Human-in-the-loop approval gate. Pauses for review, and routes accordingly."""
    # LLM agents return types.Content. Convert output to string draft.
    draft_text = ""
    if hasattr(node_input, "parts") and node_input.parts:
        draft_text = "".join([p.text for p in node_input.parts if p.text])
    elif isinstance(node_input, str):
        draft_text = node_input

    # First execution: pause and ask for feedback
    if not ctx.resume_inputs:
        yield RequestInput(
            interrupt_id="approval_interrupt",
            message=f"### RFP Response Draft Prepared\n\n{draft_text}\n\nPlease reply **'approve'** to finalize the proposal, or provide feedback for revision."
        )
        return

    # Resumed execution: check the user's input
    user_response = ctx.resume_inputs.get("approval_interrupt", "")
    if "approve" in user_response.lower():
        yield Event(output=draft_text, route="approved", state={"review_notes": user_response, "feedback": ""})
    else:
        # Save feedback to state and loop back to orchestrator
        yield Event(output=user_response, route="needs_revision", state={"feedback": user_response})

@node
def final_output_node(ctx: Context, node_input: str) -> Event:
    """Final node that formats the output on successful approval."""
    return Event(output=f"RFP response approved and finalized!\n\n{node_input}")

# 4. Define Workflow Graph
root_agent = Workflow(
    name="rfp_coordinator_workflow",
    edges=[
        Edge(from_node=START, to_node=security_checkpoint),
        Edge(from_node=security_checkpoint, to_node=orchestrator_agent, route="safe"),
        Edge(from_node=security_checkpoint, to_node=handle_security_breach, route="SECURITY_EVENT"),
        Edge(from_node=orchestrator_agent, to_node=human_review),
        Edge(from_node=human_review, to_node=final_output_node, route="approved"),
        Edge(from_node=human_review, to_node=orchestrator_agent, route="needs_revision"),
    ],
    state_schema=WorkflowState,
)

# 5. Define App
app = App(
    root_agent=root_agent,
    name="app",
    resumability_config=ResumabilityConfig(is_resumable=True)
)
