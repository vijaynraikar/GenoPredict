"""API Routes for AI Chat Assistant in GenomeAI.

Mounts POST /api/chat/query for project-aware, web-search powered conversational AI.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

logger = logging.getLogger("genomeai.chat_routes")

try:
    from backend.database.connection import get_db
    from backend.services.chat_service import process_chat_query
except ImportError:
    from database.connection import get_db
    from services.chat_service import process_chat_query

router = APIRouter()


class ChatQueryRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, description="User prompt or query message")
    conversation_history: Optional[List[Dict[str, str]]] = Field(
        default=None, description="Recent conversation turns [{'role': 'user'|'assistant', 'content': '...'}]"
    )
    analysis_id: Optional[str] = Field(default=None, description="Optional target analysis ID for context")
    sample_id: Optional[str] = Field(default=None, description="Optional target sample ID for context")
    case_id: Optional[str] = Field(default=None, description="Optional target VCF case ID for context")
    force_search: bool = Field(default=False, description="Force live Tavily web search")


@router.post("/chat/query")
async def chat_query_endpoint(
    request: ChatQueryRequest,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """AI Chat Assistant Endpoint supporting Gemini LLM, verified prediction context, and Tavily web search."""
    user_id = None
    lab_id = None
    role = None

    # If user requests private analysis/sample/case context, enforce authentication
    if request.analysis_id or request.sample_id or (request.case_id and request.case_id != "CASE-2024-001"):
        try:
            from backend.api.routes import _get_current_user_from_header

            user_ctx = _get_current_user_from_header(authorization, db=db)
            if user_ctx:
                user_id = user_ctx.get("user_id")
                lab_id = user_ctx.get("lab_id")
                role = user_ctx.get("role")
        except HTTPException as auth_err:
            logger.warning(f"Unauthorized attempt to access analysis context: {auth_err.detail}")
            raise auth_err
    elif request.case_id == "CASE-2024-001" and authorization:
        try:
            from backend.api.routes import _get_current_user_from_header

            user_ctx = _get_current_user_from_header(authorization, db=db)
            if user_ctx:
                user_id = user_ctx.get("user_id")
                lab_id = user_ctx.get("lab_id")
                role = user_ctx.get("role")
        except Exception:
            pass

    try:
        result = process_chat_query(
            message=request.message,
            conversation_history=request.conversation_history,
            analysis_id=request.analysis_id,
            sample_id=request.sample_id,
            case_id=request.case_id,
            force_search=request.force_search,
            db=db,
            user_id=user_id,
            lab_id=lab_id,
            role=role,
        )

        if not result.get("success"):
            raise HTTPException(status_code=400, detail={"message": result.get("error", "Chat request failed.")})

        return result

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected error in chat endpoint")
        raise HTTPException(status_code=500, detail={"message": f"Chat assistant error: {str(exc)}"})
