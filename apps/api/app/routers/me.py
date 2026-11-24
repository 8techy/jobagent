from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.auth import CurrentPrincipal, TenantDB
from app.models import User, UserSettings
from app.schemas import MeOut, SettingsOut, SettingsPatch

router = APIRouter(prefix="/me", tags=["me"])


def _load(db: TenantDB, principal: CurrentPrincipal) -> tuple[User, UserSettings]:
    # RLS guarantees these queries can only ever see the caller's own rows.
    user = db.scalars(select(User).where(User.id == principal.user_id)).one_or_none()
    settings = db.scalars(
        select(UserSettings).where(UserSettings.user_id == principal.user_id)
    ).one_or_none()
    if user is None or settings is None:
        raise HTTPException(status_code=404, detail="user not found")
    return user, settings


@router.get("")
def get_me(principal: CurrentPrincipal, db: TenantDB) -> MeOut:
    user, settings = _load(db, principal)
    return MeOut(
        id=user.id,
        email=user.email,
        name=user.name,
        settings=SettingsOut.model_validate(settings),
    )


@router.patch("/settings")
def patch_settings(patch: SettingsPatch, principal: CurrentPrincipal, db: TenantDB) -> SettingsOut:
    _, settings = _load(db, principal)
    for field, value in patch.model_dump(exclude_unset=True).items():
        if value is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null")
        setattr(settings, field, value)
    db.flush()
    db.refresh(settings)
    return SettingsOut.model_validate(settings)
