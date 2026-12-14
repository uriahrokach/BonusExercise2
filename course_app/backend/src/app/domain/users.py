from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.domain.google import GoogleProfile


async def save_google_user(db: AsyncSession, profile: GoogleProfile) -> User:
    """Create the user on first sign-in, or refresh what Google may have changed."""
    statement = (
        insert(User)
        .values(
            google_id=profile.sub,
            email=profile.email,
            display_name=profile.name,
            avatar_url=profile.picture,
        )
        .on_conflict_do_update(
            index_elements=[User.google_id],
            set_={"email": profile.email, "avatar_url": profile.picture},
        )
        .returning(User)
    )
    return (await db.scalars(statement)).one()
