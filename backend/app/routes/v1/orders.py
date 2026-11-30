from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from redis.asyncio import Redis

from app.core.database import get_db
from app.core.redis import get_redis
from app.services.order_service import OrderService
from app.schemas.user import UserResponse
from app.schemas.order import VendorItemsDecision,OrderResponse,OrderStatusUpdate
from app.schemas.cart import CartResponse
from app.core.security import require_seller,get_current_user
from app.models.user.user import User

router = APIRouter(prefix='/orders', tags=['orders'] )

@router.get("/seller", response_model=list[OrderResponse], status_code=status.HTTP_200_OK)
async def get_seller_orders(
    db: AsyncSession = Depends(get_db),
    seller: UserResponse = Depends(require_seller),
    redis: Redis = Depends(get_redis)
):
    service = OrderService(db)
    return await service.get_seller_orders(seller.id, redis)

@router.get("/",response_model=List[OrderResponse], status_code=status.HTTP_200_OK)
async def get_orders(db:AsyncSession = Depends(get_db),
                     current_user: User = Depends(get_current_user),
                     redis: Redis = Depends(get_redis)
                     ):
    order_service = OrderService(db)
    return await order_service.get_orders(current_user.id, redis)

@router.post('/', response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis)
):
    """Создание заказа из текущей корзины пользователя"""
    order_service = OrderService(db)
    return await order_service.create_order_from_cart(current_user.id, redis)

@router.patch("/{order_id}/vendor-confirm", response_model=OrderResponse, status_code=status.HTTP_200_OK)
async def vendor_confirm_order(
    order_id:int,
    payload:VendorItemsDecision,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    seller: UserResponse = Depends(require_seller)
):
    service = OrderService(db)
    return await service.confirm_vendor_items(
        order_id=order_id,
        seller_id=seller.id,
        decisions=payload.decisions,
        redis = redis
    )

@router.patch("/{order_id}/status", response_model=OrderResponse, status_code=status.HTTP_200_OK)
async def update_order_status(
    order_id: int,
    order_update: OrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: UserResponse = Depends(get_current_user),
):
    service = OrderService(db)
    return await service.status_order_update(order_id, order_update, current_user)
