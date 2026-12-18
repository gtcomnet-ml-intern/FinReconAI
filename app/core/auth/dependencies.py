from uuid import UUID

from fastapi import HTTPException, status

async def get_current_account_id() -> UUID:
    """
    Resolve the account ID from the fintech application's
    authenticated account context.

    This must be replaced with the real authentication integration.
    Never trust an account ID supplied by the request body,
    query parameters, or arbitrary headers.
    """
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Account authenticated integration is not configured.",
    )