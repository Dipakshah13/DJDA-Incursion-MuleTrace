"""Graph API route returning Cytoscape.js transaction networks."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.graph import GraphResponse
from app.services.graph_service import build_account_graph

router = APIRouter(prefix="/graph", tags=["Graph"])


@router.get(
    "/{account_id}",
    response_model=GraphResponse,
    summary="Get Cytoscape.js transaction network for an account",
)
def read_account_graph(
    account_id: str,
    depth: int = Query(default=2, ge=1, le=3, description="Hop depth around the account"),
    max_edges: int = Query(default=100, ge=1, le=200, description="Maximum edges to return"),
    db: Session = Depends(get_db),
) -> GraphResponse:
    """Retrieve connected accounts and directed transaction edges for Cytoscape.js."""
    return build_account_graph(
        db=db,
        account_id=account_id,
        depth=depth,
        max_edges=max_edges,
    )

