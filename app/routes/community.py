from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional
from bson import ObjectId
from datetime import datetime
from app.models.community import (
    QuestionCreate, QuestionUpdate, QuestionResponse,
    AnswerCreate, AnswerUpdate, AnswerResponse,
    CommentCreate, CommentResponse
)
from app.models.user import UserInDB
from app.middleware.auth import get_current_user
from app.database import get_collection

router = APIRouter()


# ===== QUESTION ENDPOINTS =====

@router.post("/questions", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def create_question(
    question_data: QuestionCreate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Create a new question"""
    questions_collection = get_collection("questions")
    
    question_dict = question_data.model_dump()
    question_dict["user_id"] = current_user.id
    question_dict["username"] = current_user.username
    question_dict["upvotes"] = 0
    question_dict["views"] = 0
    question_dict["answer_count"] = 0
    question_dict["is_resolved"] = False
    question_dict["created_at"] = datetime.utcnow()
    question_dict["updated_at"] = datetime.utcnow()
    
    result = await questions_collection.insert_one(question_dict)
    question_dict["_id"] = str(result.inserted_id)
    
    return QuestionResponse(**question_dict)


@router.get("/questions", response_model=List[QuestionResponse])
async def get_questions(
    tags: Optional[str] = None,
    language: Optional[str] = None,
    category: Optional[str] = None,
    user_id: Optional[str] = None,
    is_resolved: Optional[bool] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at", pattern="^(created_at|upvotes|views|answer_count)$")
):
    """Get list of questions with filters"""
    questions_collection = get_collection("questions")
    
    query = {}
    if tags:
        tag_list = [t.strip() for t in tags.split(",")]
        query["tags"] = {"$in": tag_list}
    if language:
        query["language"] = language
    if category:
        query["category"] = category
    if user_id:
        query["user_id"] = user_id
    if is_resolved is not None:
        query["is_resolved"] = is_resolved
    
    # Sort order: descending for most fields
    sort_order = -1 if sort_by in ["created_at", "upvotes", "views", "answer_count"] else 1
    
    cursor = questions_collection.find(query).sort(sort_by, sort_order).skip(skip).limit(limit)
    questions = await cursor.to_list(length=limit)
    
    for question in questions:
        question["_id"] = str(question["_id"])
    
    return questions


@router.get("/questions/{question_id}", response_model=QuestionResponse)
async def get_question(question_id: str):
    """Get question by ID and increment views"""
    questions_collection = get_collection("questions")
    
    try:
        # Increment views
        await questions_collection.update_one(
            {"_id": ObjectId(question_id)},
            {"$inc": {"views": 1}}
        )
        
        question = await questions_collection.find_one({"_id": ObjectId(question_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid question ID"
        )
    
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found"
        )
    
    question["_id"] = str(question["_id"])
    return QuestionResponse(**question)


@router.put("/questions/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: str,
    question_update: QuestionUpdate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Update question (only by author)"""
    questions_collection = get_collection("questions")
    
    try:
        question = await questions_collection.find_one({"_id": ObjectId(question_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid question ID"
        )
    
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found"
        )
    
    # Check ownership
    if question["user_id"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this question"
        )
    
    update_data = question_update.model_dump(exclude_unset=True)
    if not update_data:
        question["_id"] = str(question["_id"])
        return QuestionResponse(**question)
    
    update_data["updated_at"] = datetime.utcnow()
    
    await questions_collection.update_one(
        {"_id": ObjectId(question_id)},
        {"$set": update_data}
    )
    
    updated_question = await questions_collection.find_one({"_id": ObjectId(question_id)})
    updated_question["_id"] = str(updated_question["_id"])
    
    return QuestionResponse(**updated_question)


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """Delete question (only by author or admin)"""
    questions_collection = get_collection("questions")
    
    try:
        question = await questions_collection.find_one({"_id": ObjectId(question_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid question ID"
        )
    
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found"
        )
    
    # Check ownership or admin
    if question["user_id"] != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this question"
        )
    
    await questions_collection.delete_one({"_id": ObjectId(question_id)})
    
    # Also delete associated answers and comments
    answers_collection = get_collection("answers")
    comments_collection = get_collection("comments")
    await answers_collection.delete_many({"question_id": question_id})
    await comments_collection.delete_many({"parent_id": question_id})


@router.post("/questions/{question_id}/upvote")
async def upvote_question(
    question_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """Upvote a question"""
    questions_collection = get_collection("questions")
    votes_collection = get_collection("votes")
    
    try:
        # Check if already voted
        existing_vote = await votes_collection.find_one({
            "user_id": current_user.id,
            "target_id": question_id,
            "target_type": "question"
        })
        
        if existing_vote:
            # Remove vote
            await votes_collection.delete_one({"_id": existing_vote["_id"]})
            await questions_collection.update_one(
                {"_id": ObjectId(question_id)},
                {"$inc": {"upvotes": -1}}
            )
            return {"message": "Vote removed", "upvoted": False}
        else:
            # Add vote
            await votes_collection.insert_one({
                "user_id": current_user.id,
                "target_id": question_id,
                "target_type": "question",
                "created_at": datetime.utcnow()
            })
            await questions_collection.update_one(
                {"_id": ObjectId(question_id)},
                {"$inc": {"upvotes": 1}}
            )
            return {"message": "Question upvoted", "upvoted": True}
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid question ID"
        )


# ===== ANSWER ENDPOINTS =====

@router.post("/answers", response_model=AnswerResponse, status_code=status.HTTP_201_CREATED)
async def create_answer(
    answer_data: AnswerCreate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Create a new answer"""
    answers_collection = get_collection("answers")
    questions_collection = get_collection("questions")
    
    # Verify question exists
    try:
        question = await questions_collection.find_one({"_id": ObjectId(answer_data.question_id)})
        if not question:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Question not found"
            )
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid question ID"
        )
    
    answer_dict = answer_data.model_dump()
    answer_dict["user_id"] = current_user.id
    answer_dict["username"] = current_user.username
    answer_dict["user_role"] = current_user.role
    answer_dict["upvotes"] = 0
    answer_dict["is_accepted"] = False
    answer_dict["created_at"] = datetime.utcnow()
    answer_dict["updated_at"] = datetime.utcnow()
    
    result = await answers_collection.insert_one(answer_dict)
    answer_dict["_id"] = str(result.inserted_id)
    
    # Increment answer count on question
    await questions_collection.update_one(
        {"_id": ObjectId(answer_data.question_id)},
        {"$inc": {"answer_count": 1}}
    )
    
    return AnswerResponse(**answer_dict)


@router.get("/questions/{question_id}/answers", response_model=List[AnswerResponse])
async def get_answers(
    question_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100)
):
    """Get answers for a question"""
    answers_collection = get_collection("answers")
    
    # Sort: accepted first, then by upvotes, then by creation date
    cursor = answers_collection.find({"question_id": question_id}).sort([
        ("is_accepted", -1),
        ("upvotes", -1),
        ("created_at", 1)
    ]).skip(skip).limit(limit)
    
    answers = await cursor.to_list(length=limit)
    
    for answer in answers:
        answer["_id"] = str(answer["_id"])
    
    return answers


@router.put("/answers/{answer_id}", response_model=AnswerResponse)
async def update_answer(
    answer_id: str,
    answer_update: AnswerUpdate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Update answer (only by author)"""
    answers_collection = get_collection("answers")
    
    try:
        answer = await answers_collection.find_one({"_id": ObjectId(answer_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid answer ID"
        )
    
    if not answer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Answer not found"
        )
    
    if answer["user_id"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this answer"
        )
    
    update_data = answer_update.model_dump(exclude_unset=True)
    if not update_data:
        answer["_id"] = str(answer["_id"])
        return AnswerResponse(**answer)
    
    update_data["updated_at"] = datetime.utcnow()
    
    await answers_collection.update_one(
        {"_id": ObjectId(answer_id)},
        {"$set": update_data}
    )
    
    updated_answer = await answers_collection.find_one({"_id": ObjectId(answer_id)})
    updated_answer["_id"] = str(updated_answer["_id"])
    
    return AnswerResponse(**updated_answer)


@router.post("/answers/{answer_id}/accept")
async def accept_answer(
    answer_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """Accept an answer (only by question author)"""
    answers_collection = get_collection("answers")
    questions_collection = get_collection("questions")
    
    try:
        answer = await answers_collection.find_one({"_id": ObjectId(answer_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid answer ID"
        )
    
    if not answer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Answer not found"
        )
    
    # Verify user is question author
    question = await questions_collection.find_one({"_id": ObjectId(answer["question_id"])})
    if question["user_id"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only question author can accept answers"
        )
    
    # Unaccept any previously accepted answers
    await answers_collection.update_many(
        {"question_id": answer["question_id"]},
        {"$set": {"is_accepted": False}}
    )
    
    # Accept this answer
    await answers_collection.update_one(
        {"_id": ObjectId(answer_id)},
        {"$set": {"is_accepted": True}}
    )
    
    # Mark question as resolved
    await questions_collection.update_one(
        {"_id": ObjectId(answer["question_id"])},
        {"$set": {"is_resolved": True}}
    )
    
    return {"message": "Answer accepted"}


@router.post("/answers/{answer_id}/upvote")
async def upvote_answer(
    answer_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """Upvote an answer"""
    answers_collection = get_collection("answers")
    votes_collection = get_collection("votes")
    
    try:
        existing_vote = await votes_collection.find_one({
            "user_id": current_user.id,
            "target_id": answer_id,
            "target_type": "answer"
        })
        
        if existing_vote:
            await votes_collection.delete_one({"_id": existing_vote["_id"]})
            await answers_collection.update_one(
                {"_id": ObjectId(answer_id)},
                {"$inc": {"upvotes": -1}}
            )
            return {"message": "Vote removed", "upvoted": False}
        else:
            await votes_collection.insert_one({
                "user_id": current_user.id,
                "target_id": answer_id,
                "target_type": "answer",
                "created_at": datetime.utcnow()
            })
            await answers_collection.update_one(
                {"_id": ObjectId(answer_id)},
                {"$inc": {"upvotes": 1}}
            )
            return {"message": "Answer upvoted", "upvoted": True}
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid answer ID"
        )


# ===== COMMENT ENDPOINTS =====

@router.post("/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
async def create_comment(
    comment_data: CommentCreate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Create a comment on a question or answer"""
    comments_collection = get_collection("comments")
    
    comment_dict = comment_data.model_dump()
    comment_dict["user_id"] = current_user.id
    comment_dict["username"] = current_user.username
    comment_dict["created_at"] = datetime.utcnow()
    
    result = await comments_collection.insert_one(comment_dict)
    comment_dict["_id"] = str(result.inserted_id)
    
    return CommentResponse(**comment_dict)


@router.get("/comments/{parent_type}/{parent_id}", response_model=List[CommentResponse])
async def get_comments(
    parent_type: str,
    parent_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100)
):
    """Get comments for a question or answer"""
    comments_collection = get_collection("comments")
    
    cursor = comments_collection.find({
        "parent_type": parent_type,
        "parent_id": parent_id
    }).sort("created_at", 1).skip(skip).limit(limit)
    
    comments = await cursor.to_list(length=limit)
    
    for comment in comments:
        comment["_id"] = str(comment["_id"])
    
    return comments
