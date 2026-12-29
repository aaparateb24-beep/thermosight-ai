import logging
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.database.base import Base
from app.database.session import engine
from app.models import User  # noqa: F401 - ensures all models are registered

logger = logging.getLogger(__name__)


def init_db(db: Session) -> None:
    """Create tables if not present (Alembic is preferred for production migrations)."""
    Base.metadata.create_all(bind=engine)

    if settings.BOOTSTRAP_ADMIN_EMAIL and settings.BOOTSTRAP_ADMIN_PASSWORD:
        existing = (
            db.query(User)
            .filter(User.email == settings.BOOTSTRAP_ADMIN_EMAIL.lower())
            .first()
        )
        if not existing:
            admin = User(
                email=settings.BOOTSTRAP_ADMIN_EMAIL.lower(),
                full_name=settings.BOOTSTRAP_ADMIN_NAME,
                hashed_password=hash_password(settings.BOOTSTRAP_ADMIN_PASSWORD),
                role="administrator",
                department="Engineering Administration",
                is_active=True,
            )
            db.add(admin)
            db.commit()
            logger.info("Bootstrapped administrator user: %s", admin.email)
