from app.core.database import get_db
from app.core.security import get_current_user
from app.schemas.user import UserResponse, UserUpdate, UserPublicResponse, ChangePasswordSchema
from app.services.user_service import UserService
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user.user import User

router = APIRouter(prefix='/users', tags=['users'])


@router.get('/me', response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch('/me', response_model=UserResponse)
async def update_current_user(
    user_update: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await UserService(db).update_user(current_user.id, user_update)


@router.post('/me/change-password', status_code=status.HTTP_200_OK)
async def change_password(
    data: ChangePasswordSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await UserService(db).change_password(current_user.id, data.old_password, data.new_password)
    return {"message": "Password changed"}


@router.get('/{user_id}', response_model=UserPublicResponse, status_code=status.HTTP_200_OK)
async def get_user(user_id: int, db: AsyncSession = Depends(get_db),
                   current_user: User = Depends(get_current_user)):
    return await UserService(db).get_by_id(user_id)
