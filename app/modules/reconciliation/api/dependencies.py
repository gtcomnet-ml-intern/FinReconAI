from uuid import UUID

from fastapi import HTTPException, status

from app.core.auth.dependencies import get_current_account_id



__all__ = ["get_current_account_id"]