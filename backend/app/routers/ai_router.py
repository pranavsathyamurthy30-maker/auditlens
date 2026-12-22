"""AI endpoints for RBAC-filtered semantic search and RAG question answering."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.ai.rag import answer_question, semantic_search
from app.audit import log_action
from app.auth import allowed_sensitivities_for, get_client_ip, get_current_user
from app.database import get_db
from app.models import User
from app.schemas import AIQueryRequest, AIQueryResponse, SearchRequest, SearchResponse

router = APIRouter(prefix="/api/ai", tags=["AI & Semantic Search"])


@router.post("/search", response_model=SearchResponse)
def search_documents(
    payload: SearchRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run RBAC-filtered semantic search across indexed document chunks."""
    allowed = allowed_sensitivities_for(current_user.role)
    results = semantic_search(payload.query, allowed, top_k=payload.top_k)

    top_doc_id = results[0]["document_id"] if results else None
    top_sens = results[0]["sensitivity"] if results else None
    log_action(
        db=db,
        user=current_user,
        action="SEARCH",
        document_id=top_doc_id,
        sensitivity=top_sens,
        ip_address=get_client_ip(request),
        status="SUCCESS",
        details=f"Semantic search: '{payload.query[:80]}' ({len(results)} hits)",
    )
    return SearchResponse(query=payload.query, results=results)


@router.post("/query", response_model=AIQueryResponse)
def ai_query(
    payload: AIQueryRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Answer a natural-language question using RBAC-filtered RAG with citations."""
    allowed = allowed_sensitivities_for(current_user.role)
    result = answer_question(payload.question, allowed, top_k=payload.top_k)

    citations = result["citations"]
    top_doc_id = citations[0]["document_id"] if citations else None
    top_sens = citations[0]["sensitivity"] if citations else None
    log_action(
        db=db,
        user=current_user,
        action="AI_QUERY",
        document_id=top_doc_id,
        sensitivity=top_sens,
        ip_address=get_client_ip(request),
        status="SUCCESS",
        details=f"RAG query ({result['mode']}): '{payload.question[:80]}'",
    )
    return AIQueryResponse(**result)
