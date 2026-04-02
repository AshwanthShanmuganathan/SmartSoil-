from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


# Question Models
class QuestionBase(BaseModel):
    title: str = Field(..., min_length=10, max_length=200)
    description: str = Field(..., min_length=20)
    tags: List[str] = []
    category: str  # e.g., "Crop Care", "Pest Control", "Irrigation", "Fertilizer", "Market"
    language: str = "en"  # en, ta, hi, te, pa


class QuestionCreate(QuestionBase):
    pass


class QuestionUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=10, max_length=200)
    description: Optional[str] = Field(None, min_length=20)
    tags: Optional[List[str]] = None
    category: Optional[str] = None
    is_resolved: Optional[bool] = None


class QuestionInDB(QuestionBase):
    id: str = Field(alias="_id")
    user_id: str
    username: str  # Denormalized for performance
    upvotes: int = 0
    views: int = 0
    answer_count: int = 0
    is_resolved: bool = False
    created_at: datetime
    updated_at: datetime
    
    class Config:
        populate_by_name = True


class QuestionResponse(QuestionInDB):
    pass


# Answer Models
class AnswerBase(BaseModel):
    content: str = Field(..., min_length=20)


class AnswerCreate(AnswerBase):
    question_id: str


class AnswerUpdate(BaseModel):
    content: Optional[str] = Field(None, min_length=20)


class AnswerInDB(AnswerBase):
    id: str = Field(alias="_id")
    question_id: str
    user_id: str
    username: str  # Denormalized
    user_role: str  # To show expert badge
    upvotes: int = 0
    is_accepted: bool = False
    created_at: datetime
    updated_at: datetime
    
    class Config:
        populate_by_name = True


class AnswerResponse(AnswerInDB):
    pass


# Comment Models
class CommentBase(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)


class CommentCreate(CommentBase):
    parent_id: str  # ID of question or answer
    parent_type: str  # "question" or "answer"


class CommentInDB(CommentBase):
    id: str = Field(alias="_id")
    parent_id: str
    parent_type: str
    user_id: str
    username: str  # Denormalized
    created_at: datetime
    
    class Config:
        populate_by_name = True


class CommentResponse(CommentInDB):
    pass


# Vote Models
class VoteAction(BaseModel):
    action: str  # "upvote" or "remove_upvote"
