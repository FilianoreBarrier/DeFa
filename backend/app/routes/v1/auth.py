from app.core.database import get_db
from app.core.security import (
    create_access_token, get_current_user, require_seller, security,
)
from app.schemas.user import LoginSchema, UserCreate, UserResponse
from app.services.user_service import UserService
from app.services.auth import AuthService
from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix='/auth', tags=['auth'])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    user_service = UserService(db)
    return await user_service.create_user(user_data)


@router.post('/login', status_code=status.HTTP_200_OK)
async def login_user(login_data: LoginSchema, db: AsyncSession = Depends(get_db)):
    auth_service = AuthService(db)
    auth = await auth_service.authenticate_user(login_data.email, login_data.password)
    access_token = create_access_token(subject=auth.id)
    return {
        "access_token": access_token,
        "user": UserResponse.model_validate(auth),
    }


@router.get('/users-activity', response_model=list[UserResponse], status_code=status.HTTP_200_OK)
async def get_users_activity(
    db: AsyncSession = Depends(get_db),
    seller: UserResponse = Depends(require_seller),
):
    user_service = UserService(db)
    return await user_service.list_users()


@router.post('/logout')
async def logout(
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    auth_service = AuthService(db)
    await auth_service.blacklist_token(credentials.credentials)
    return {"message": "Successfully logged out"}
