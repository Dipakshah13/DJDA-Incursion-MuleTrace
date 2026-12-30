"""Pydantic schemas for Cytoscape.js-compatible transaction graph responses."""

from pydantic import BaseModel


class CytoscapeNodeData(BaseModel):
    """Node attributes compatible with Cytoscape.js."""

    id: str
    label: str
    type: str = "account"
    risk_score: float = 0.0
    risk_level: str = "LOW"
    is_flagged: bool = False
    is_center: bool = False


class CytoscapeNode(BaseModel):
    """Cytoscape.js node wrapper."""

    data: CytoscapeNodeData


class CytoscapeEdgeData(BaseModel):
    """Directed transaction edge attributes compatible with Cytoscape.js."""

    id: str
    source: str
    target: str
    amount: float
    timestamp: str
    channel: str | None = None


class CytoscapeEdge(BaseModel):
    """Cytoscape.js edge wrapper."""

    data: CytoscapeEdgeData


class GraphResponse(BaseModel):
    """Cytoscape.js graph payload for an account's transaction network."""

    center_account_id: str
    nodes: list[CytoscapeNode]
    edges: list[CytoscapeEdge]

