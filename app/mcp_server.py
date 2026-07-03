# ruff: noqa
import sys
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP Server
mcp = FastMCP("RFP Knowledge Base Server")

@mcp.tool()
def search_proposal_knowledge_base(query: str) -> str:
    """Search the historical proposal database for matches to a query.
    
    Args:
        query: The topic or requirement to look up in past answered proposals.
    """
    query_lower = query.lower()
    if "security" in query_lower or "compliance" in query_lower or "encryption" in query_lower:
        return (
            "Historical Answer: Our application utilizes AES-256 encryption at rest and TLS 1.3 in transit. "
            "We undergo annual SOC 2 Type II audits covering Security, Availability, and Confidentiality, "
            "and we perform quarterly external penetration testing. Customer data is strictly isolated."
        )
    elif "sla" in query_lower or "uptime" in query_lower or "support" in query_lower:
        return (
            "Historical Answer: We guarantee a 99.9% uptime SLA for production workloads. "
            "Monitoring is done 24/7/365, with standard incident response times of 30 minutes for P1, "
            "2 hours for P2, and next-business-day for P3."
        )
    elif "backup" in query_lower or "disaster recovery" in query_lower or "dr" in query_lower:
        return (
            "Historical Answer: Backups are taken hourly (incremental) and daily (full). They are encrypted "
            "and replicated across multiple geographic regions (multi-region GCP setup). "
            "The recovery time objective (RTO) is under 4 hours, and recovery point objective (RPO) is under 1 hour."
        )
    elif "integration" in query_lower or "api" in query_lower or "sso" in query_lower:
        return (
            "Historical Answer: Our platform exposes a comprehensive, versioned REST API. "
            "Authentication is handled via OAuth 2.0 or API Keys. Single Sign-On (SSO) is supported "
            "out of the box using SAML 2.0 or OIDC (e.g., Okta, Azure AD)."
        )
    return "No exact match found in historical proposals. Please draft from scratch based on custom user requirements."

@mcp.tool()
def get_product_features(product_name: str) -> str:
    """Retrieve official product features and technical specifications.
    
    Args:
        product_name: The name of the product or module to query.
    """
    product_lower = product_name.lower()
    if "cloud" in product_lower or "saas" in product_lower:
        return (
            "Product Specs: Fully managed cloud deployment hosted on Google Cloud Platform. "
            "Key features: Auto-scaling (Kubernetes based), Cloud SQL HA database layer, Cloud Storage "
            "for assets, and Cloud Armor for DDoS and web application firewall security."
        )
    elif "api" in product_lower or "developer" in product_lower:
        return (
            "Product Specs: Developer Portal module. Features: OpenAPI 3.0 specification interactive documentation, "
            "rate-limiting, request tracing, and usage analytics dashboards."
        )
    return f"Product Specs for '{product_name}': Enterprise grade solution, modular architecture, RESTful API support, SSO/SAML integration."

@mcp.tool()
def retrieve_proposal_template(industry: str) -> str:
    """Retrieve the standard RFP proposal formatting template for a given industry.
    
    Args:
        industry: The industry domain (e.g. Finance, Healthcare, Government, Tech).
    """
    ind_lower = industry.lower()
    if "finance" in ind_lower or "banking" in ind_lower:
        return "Finance Proposal Outline:\n1. Executive Summary\n2. Financial Regulations Compliance (SOX, PCI-DSS)\n3. Technical Solution & Encryption\n4. Business Continuity Plan (BCP)\n5. Auditing & Reporting Features"
    elif "healthcare" in ind_lower or "health" in ind_lower:
        return "Healthcare Proposal Outline:\n1. Executive Summary\n2. HIPAA & HITECH Compliance Assurance\n3. Patient Data Privacy & Encryption\n4. System Integrations (HL7/FHIR)\n5. Disaster Recovery Plan"
    elif "gov" in ind_lower or "federal" in ind_lower:
        return "Government Proposal Outline:\n1. Executive Summary\n2. FedRAMP / SOC2 Compliance Status\n3. Security & Access Control (MFA)\n4. Section 508 Accessibility Compliance\n5. Implementation Timeline"
    return "Tech Proposal Outline:\n1. Executive Summary\n2. Technical Architecture & GCP Hosting\n3. Security & Compliance (SOC 2)\n4. Uptime SLA & Support Plans\n5. Pricing & Case Studies"

if __name__ == "__main__":
    mcp.run()
