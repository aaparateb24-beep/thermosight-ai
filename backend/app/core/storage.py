from abc import ABC, abstractmethod
from pathlib import Path
import uuid
import re

from app.core.config import settings
from app.core.security import safe_resolve_path


def _sanitize_extension(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if re.match(r"^\.[a-z0-9]{1,8}$", suffix):
        return suffix
    return ".bin"


class StorageBackend(ABC):
    @abstractmethod
    def save_bytes(self, category: str, original_filename: str, data: bytes) -> str:
        """Store bytes and return a safe relative storage key."""

    @abstractmethod
    def read_bytes(self, storage_key: str) -> bytes:
        """Read bytes for a given storage key."""

    @abstractmethod
    def resolve_local_path(self, storage_key: str) -> Path:
        """Resolve local filesystem path (for CV/ML libraries)."""

    @abstractmethod
    def exists(self, storage_key: str) -> bool:
        """Check whether storage key exists."""

    @abstractmethod
    def delete(self, storage_key: str) -> None:
        """Delete object if present."""


class LocalStorageBackend(StorageBackend):
    ALLOWED_CATEGORIES = {
        "uploads",
        "processed",
        "reports",
        "models",
        "datasets",
        "explainability",
        "comparisons",
    }

    def __init__(self, root_dir: Path | None = None):
        self.root_dir = (root_dir or settings.storage_root).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        for cat in self.ALLOWED_CATEGORIES:
            (self.root_dir / cat).mkdir(parents=True, exist_ok=True)

    def _validate_category(self, category: str) -> str:
        if category not in self.ALLOWED_CATEGORIES:
            raise ValueError(f"Unsupported storage category: {category}")
        return category

    def save_bytes(self, category: str, original_filename: str, data: bytes) -> str:
        cat = self._validate_category(category)
        ext = _sanitize_extension(original_filename)
        filename = f"{uuid.uuid4().hex}{ext}"
        rel_key = f"{cat}/{filename}"
        dest = safe_resolve_path(self.root_dir, rel_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return rel_key

    def save_named_bytes(self, category: str, subfolder: str, filename: str, data: bytes) -> str:
        cat = self._validate_category(category)
        safe_sub = re.sub(r"[^a-zA-Z0-9_-]", "_", subfolder)
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", Path(filename).name)
        rel_key = f"{cat}/{safe_sub}/{safe_name}"
        dest = safe_resolve_path(self.root_dir, rel_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return rel_key

    def read_bytes(self, storage_key: str) -> bytes:
        path = self.resolve_local_path(storage_key)
        return path.read_bytes()

    def resolve_local_path(self, storage_key: str) -> Path:
        return safe_resolve_path(self.root_dir, storage_key)

    def exists(self, storage_key: str) -> bool:
        try:
            return self.resolve_local_path(storage_key).is_file()
        except ValueError:
            return False

    def delete(self, storage_key: str) -> None:
        try:
            path = self.resolve_local_path(storage_key)
            if path.is_file():
                path.unlink()
        except ValueError:
            return


def get_storage() -> LocalStorageBackend:
    return LocalStorageBackend(settings.storage_root)
