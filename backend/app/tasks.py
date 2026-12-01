import asyncio
import logging
from redis.asyncio import from_url

from app.celery_app import celery
from app.core.database import SessionLocal
from app.core.redis import REDIS_URL

from app.models.user.user import User  # noqa: F401
from app.models.product.category import Category  # noqa: F401
from app.models.product.product import Product  # noqa: F401
from app.models.order.order import Order, OrderStatus  # noqa: F401
from app.models.order.order_item import OrderItem  # noqa: F401

from app.repositories.order_repository import OrderRepository
from app.services.order_service import OrderService

logger = logging.getLogger(__name__)


async def _handle_order_timeout(order_id: int) -> str:
    redis = from_url(REDIS_URL, encoding="utf-8", decode_responses = True)
    try:
        async with redis.lock(f'lock:order:{order_id}', timeout=10):
            async with SessionLocal() as db:
                repo = OrderRepository(db)
                order = await repo.get_order_with_items(order_id)

                if not order:
                    return f'Order {order_id} not found'

                if order.status not in (OrderStatus.UNPAID, OrderStatus.CHANGED):
                    return   f'Order {order_id} already finalized ({order.status.value})'

                OrderService.recalculate_order_state(order, is_timeout=True)
                await db.commit()
                await redis.delete(f'order_deadline:{order_id}')

                logger.info(f'Order {order_id} timeout processed -> new status: {order.status.value}')
                return f"Order {order_id} updated to {order.status.value}"
    finally:
        await redis.aclose()

@celery.task(name="process_order_confirmation_timeout")
def process_order_confirmation_timeout(order_id:int) -> str:
    return asyncio.run(_handle_order_timeout(order_id))
