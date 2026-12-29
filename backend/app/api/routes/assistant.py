from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.assistant.service import build_grounding_context, generate_assistant_reply
from app.database.session import get_db
from app.models.entities import AssistantConversation, AssistantMessage, User
from app.schemas.schemas import (
    AssistantChatRequest,
    AssistantConversationOut,
    AssistantMessageOut,
)

router = APIRouter(prefix="/assistant", tags=["AI Inspection Assistant"])


@router.post("/chat", response_model=AssistantMessageOut)
async def chat(
    payload: AssistantChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = None
    if payload.conversation_id:
        conv = (
            db.query(AssistantConversation)
            .filter(
                AssistantConversation.id == payload.conversation_id,
                AssistantConversation.user_id == current_user.id,
            )
            .first()
        )
    if not conv:
        conv = AssistantConversation(
            user_id=current_user.id,
            title=payload.message.strip()[:80],
            inspection_id=payload.inspection_id,
            equipment_id=payload.equipment_id,
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
    else:
        if payload.inspection_id:
            conv.inspection_id = payload.inspection_id
        if payload.equipment_id:
            conv.equipment_id = payload.equipment_id
        db.commit()

    user_msg = AssistantMessage(
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
    )
    db.add(user_msg)
    db.commit()

    context, sources = build_grounding_context(
        db=db,
        inspection_id=conv.inspection_id,
        equipment_id=conv.equipment_id,
        question=payload.message,
    )
    reply_text, provider = await generate_assistant_reply(payload.message, context)

    assistant_msg = AssistantMessage(
        conversation_id=conv.id,
        role="assistant",
        content=reply_text,
        provider_used=provider,
        source_references=sources,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)
    return AssistantMessageOut.model_validate(assistant_msg)


@router.get("/conversations", response_model=List[AssistantConversationOut])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convs = (
        db.query(AssistantConversation)
        .filter(AssistantConversation.user_id == current_user.id)
        .order_by(AssistantConversation.updated_at.desc())
        .limit(30)
        .all()
    )
    out: List[AssistantConversationOut] = []
    for c in convs:
        msgs = (
            db.query(AssistantMessage)
            .filter(AssistantMessage.conversation_id == c.id)
            .order_by(AssistantMessage.created_at.asc())
            .all()
        )
        out.append(
            AssistantConversationOut(
                id=c.id,
                title=c.title,
                inspection_id=c.inspection_id,
                equipment_id=c.equipment_id,
                messages=[AssistantMessageOut.model_validate(m) for m in msgs],
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
        )
    return out


@router.delete("/conversations/{conv_id}", status_code=204)
def delete_conversation(
    conv_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(AssistantConversation)
        .filter(
            AssistantConversation.id == conv_id,
            AssistantConversation.user_id == current_user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return None
