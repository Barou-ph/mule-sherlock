from pydantic import BaseModel, Field
from typing import Any

class AccountSummary(BaseModel):
    account_id: str
    risk_score: int
    risk_level: str
    transaction_count: int
    counterparties: int
    total_inflow: float | None = None
    total_outflow: float | None = None
    flags: list[str] = Field(default_factory=list)
    data_source: str

class AccountListResponse(BaseModel):
    items: list[AccountSummary]
    total: int
    page: int
    page_size: int

class NetworkNode(BaseModel):
    id: str
    label: str
    risk_score: int
    risk_level: str
    is_focus: bool = False

class NetworkEdge(BaseModel):
    source: str
    target: str
    amount: float
    transaction_count: int

class NetworkResponse(BaseModel):
    account_id: str
    directed: bool
    nodes: list[NetworkNode]
    edges: list[NetworkEdge]
    note: str | None = None

class InvestigationReport(BaseModel):
    account_id: str
    title: str
    risk_score: int
    risk_level: str
    executive_summary: str
    findings: list[dict[str, Any]]
    limitations: list[str]
    recommended_actions: list[str]
