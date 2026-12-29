from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.database.session import get_db
from app.ml.trainer import get_hardware_info, is_torch_available
from app.models.entities import User
from app.schemas.schemas import UserOut, UserRoleUpdate

router = APIRouter(prefix="/users", tags=["Users & System"])


@router.get("", response_model=List[UserOut])
def list_users(
    _admin: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    return [UserOut.model_validate(u) for u in db.query(User).order_by(User.created_at.desc()).all()]


@router.put("/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: str,
    payload: UserRoleUpdate,
    _admin: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/system-status")
def system_status(_user: User = Depends(get_current_user)):
    llm_configured = (settings.LLM_PROVIDER or "none").lower() != "none" and bool(settings.LLM_API_KEY.strip())
    return {
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_dialect": "postgresql" if "postgres" in settings.DATABASE_URL else "sqlite",
        "storage_backend": settings.STORAGE_BACKEND,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "pytorch_available": is_torch_available(),
        "hardware_info": get_hardware_info(),
        "llm_provider": settings.LLM_PROVIDER if llm_configured else "none (offline grounded fallback)",
        "llm_configured": llm_configured,
    }
