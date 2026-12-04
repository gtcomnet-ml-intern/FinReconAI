from uuid import UUID

from fastapi import HTTPException, status

async def get_current_account_id() -> UUID:
    """
    Replace this implementation with the fintech application's
    authenticated account context.

    Do not read account_id from an arbitrary request header or body.
    """
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Account authenticated integration is not configured.",
    )