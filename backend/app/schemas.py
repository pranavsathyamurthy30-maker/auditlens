"""Pydantic schemas for request validation and API response serialization."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------
class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ---------- Documents ----------
class DocumentSummary(BaseModel):
    id: int
    title: str
    filename: str
    file_type: str
    category: str
    sensitivity: str
    tags: list[str]
    summary: str
    chunk_count: int
    uploaded_by: Optional[int] = None
    created_at: datetime


class DocumentDetail(DocumentSummary):
    content_text: str


# ---------- AI / Search ----------
class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=15)


class CitationChunk(BaseModel):
    document_id: int
    title: str
    category: str
    sensitivity: str
    chunk_index: int
    score: float
    excerpt: str


class SearchResponse(BaseModel):
    query: str
    results: list[CitationChunk]


class AIQueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=10)


class AIQueryResponse(BaseModel):
    question: str
    answer: str
    mode: str  # "openai" | "local_fallback"
    citations: list[CitationChunk]


# ---------- Analytics & Audit Logs ----------
class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    user_email: Optional[str] = None
    role: str
    action: str
    document_id: Optional[int] = None
    sensitivity: Optional[str] = None
    ip_address: str
    status: str
    details: str
    timestamp: datetime

    class Config:
        from_attributes = True


class AnomalyAlert(BaseModel):
    user_id: Optional[int] = None
    user_email: str
    role: str
    date: str
    risk_score: int
    severity: str  # Low | Medium | High | Critical
    total_actions: int
    off_hours_count: int
    denied_count: int
    confidential_access_count: int
    burst_rate: int
    reason: str
