from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis
from datetime import datetime,timedelta,timezone

from app.models.user.user import UserRole
from app.schemas.user import UserResponse

from app.core.exceptions import raise_user_not_found, raise_order_not_found
from app.models.order.order import OrderStatus
from app.models.order.order_item import OrderItem, ItemVendorStatus
from app.repositories.order_repository import OrderRepository
from app.repositories.product_repository import ProductRepository
from app.repositories.user_repository import UserRepository
from app.schemas.order import OrderCreate, OrderResponse, OrderStatusUpdate
from app.services.cart_service import CartService

CANCELLABLE_STATUSES = {OrderStatus.UNPAID, OrderStatus.PAID, OrderStatus.PROCESSING}
ORDER_CONFIRM_TTL = 40*60

class OrderService:

    def __init__(self, db: AsyncSession):
        self.db = db
        self.order_repository = OrderRepository(db)
        self.product_repository = ProductRepository(db)
        self.user_repository = UserRepository(db)

    async def _attach_ttl(self, order_data: OrderResponse, redis: Redis) -> OrderResponse:
        if order_data.status in (OrderStatus.UNPAID, OrderStatus.CHANGED):
            ttl = await redis.ttl(f"order_deadline:{order_data.id}")
            order_data.ttl_seconds = ttl if ttl and ttl > 0 else 0
        else:
            order_data.ttl_seconds = None
        return order_data

    async def get_orders(self, user_id: int, redis: Redis) -> list[OrderResponse]:
        if not await self.user_repository.get_by_id(user_id):
            raise_user_not_found(user_id)
        orders = await self.order_repository.get_by_user_id(user_id)
        result = []
        for order in orders:
            dto = OrderResponse.model_validate(order)
            result.append(await self._attach_ttl(dto, redis))
        return result

    async def status_order_update(
        self,
        id: int,
        order_update: OrderStatusUpdate,
        user: UserResponse,
    ) -> OrderResponse:
        order = await self.order_repository.get_by_id(id)
        if not order:
            raise_order_not_found(id)

        is_owner = order.user_id == user.id
        is_seller = user.role == UserRole.SELLER

        if is_owner and order_update.status == OrderStatus.CANCELLED:
            # покупатель отменяет собственный заказ
            if order.status not in CANCELLABLE_STATUSES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Order can no longer be cancelled",
                )
        elif is_seller:
            # продавец меняет статус только заказов со своими товарами
            seller_orders = await self.order_repository.get_orders_by_seller(user.id)
            if not any(o.id == id for o in seller_orders):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have permission to update this order",
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to update this order",
            )

        if order.status == OrderStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot modify a cancelled order",
            )
        try:
            await self.order_repository.status_update(id, order_update)
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            raise

        # перечитываем с позициями, иначе lazy-load order_items в async упадёт
        full_order = await self.order_repository.get_order_with_items(id)
        return OrderResponse.model_validate(full_order)

    async def get_seller_orders(self, seller_id: int, redis: Redis) -> list[OrderResponse]:
        if not await self.user_repository.get_by_id(seller_id):
            raise_user_not_found(seller_id)

        orders = await self.order_repository.get_orders_by_seller(seller_id)
        result: list[OrderResponse] = []
        for order in orders:
            order_data = OrderResponse.model_validate(order)
            order_data.total_price = round(
                sum(
                    float(item.price) * item.quantity
                    for item in order.order_items
                    if item.vendor_status != ItemVendorStatus.REJECTED
                ),
                2,
            )
            result.append(await self._attach_ttl(order_data, redis))
        return result

    async def create_order_from_cart(self, user_id: int, redis:Redis) -> OrderResponse:
        cart_service = CartService(self.db, redis)
        cart_data = await cart_service.get_raw_cart(user_id)
        if not cart_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot create an order from an empty cart",
            )

        if not await self.user_repository.get_by_id(user_id):
            raise_user_not_found(user_id)

        # Один запрос вместо N+1
        products = {
            p.id: p
            for p in await self.product_repository.get_multiple_by_ids(list(cart_data))
        }

        total_price = 0.0
        items: list[OrderItem] = []
        for product_id, quantity in cart_data.items():
            if quantity <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Product quantity must be greater than zero",
                )
            product = products.get(product_id)
            if not product:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Product with id {product_id} not found",
                )
            total_price += float(product.price) * quantity
            items.append(
                OrderItem(product_id=product.id, quantity=quantity, price=float(product.price))
            )

        # Заказ и позиции сохраняются одной транзакцией: репозитории только flush,
        # единственный commit — здесь.
        try:
            new_order = await self.order_repository.create(
                order_data=OrderCreate(user_id=user_id),
                total_price=round(total_price, 2),
            )
            new_order.confirmation_deadline = (
                datetime.now(timezone.utc).replace(tzinfo=None)
                + timedelta(seconds=ORDER_CONFIRM_TTL)
            )
            for item in items:
                item.order_id = new_order.id
                item.vendor_status = ItemVendorStatus.PENDING
            await self.order_repository.create_items(items)
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            raise

        await redis.set(f"order_deadline:{new_order.id}", "1", ex=ORDER_CONFIRM_TTL)
        from app.tasks import process_order_confirmation_timeout
        process_order_confirmation_timeout.apply_async(
            args=[new_order.id],
            countdown=ORDER_CONFIRM_TTL,
        )
        await cart_service.clear_cart(user_id)

        full_order = await self.order_repository.get_order_with_items(new_order.id)
        return OrderResponse.model_validate(full_order)

    async def confirm_vendor_items(
        self,
        order_id: int,
        seller_id: int,
        decisions: dict[int, ItemVendorStatus],
        redis: Redis,
    ) -> OrderResponse:
        # Защита от гонки: если 2 продавца нажмут кнопку в одну миллисекунду
        async with redis.lock(f"lock:order:{order_id}", timeout=5):
            # Загружаем заказ вместе с order_items и product (чтобы знать product.owner_id)
            order = await self.order_repository.get_order_with_items_and_products(order_id)
            if not order:
                raise_order_not_found(order_id)

            if order.status not in (OrderStatus.UNPAID, OrderStatus.CHANGED):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Заказ уже сформирован или отменён",
                )

            # Находим позиции этого продавца в заказе
            seller_items = [
                item for item in order.order_items
                if item.product.owner_id == seller_id
            ]
            if not seller_items:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="В этом заказе нет ваших товаров",
                )

            # Применяем решения продавца только к его позициям
            updated_any = False
            for item in seller_items:
                if item.id in decisions:
                    new_status = decisions[item.id]
                    if new_status not in (ItemVendorStatus.CONFIRMED, ItemVendorStatus.REJECTED):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Допустимы только статусы Confirmed или Rejected",
                        )
                    item.vendor_status = new_status
                    updated_any = True

            if not updated_any:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Не передано ни одного корректного ID позиции продавца",
                )

            # Пересчитываем общий статус заказа и итоговую сумму
            self.recalculate_order_state(order, is_timeout=False)

            try:
                await self.db.commit()
            except Exception:
                await self.db.rollback()
                raise

            # Если все продавцы ответили (заказ ушёл в Shipped/Changed/Cancelled), удаляем таймер из Redis
            if order.status in (OrderStatus.SHIPPED, OrderStatus.CHANGED, OrderStatus.CANCELLED):
                await redis.delete(f"order_deadline:{order_id}")

            full_order = await self.order_repository.get_order_with_items(order_id)
            return OrderResponse.model_validate(full_order)

    @staticmethod
    def recalculate_order_state(order, is_timeout: bool = False) -> None:
        """Единая логика пересчёта статуса заказа (для ответа продавца и для таймера Celery)."""
        if is_timeout:
            # Всех, кто не успел за 40 минут (Pending), переводим в Rejected
            for item in order.order_items:
                if item.vendor_status == ItemVendorStatus.PENDING:
                    item.vendor_status = ItemVendorStatus.REJECTED

        statuses = {item.vendor_status for item in order.order_items}

        # Если кто-то ещё не ответил и время не вышло — ждём остальных
        if ItemVendorStatus.PENDING in statuses:
            return

        # Все ответили (или вышло время)
        if statuses == {ItemVendorStatus.CONFIRMED}:
            order.status = OrderStatus.SHIPPED
        elif ItemVendorStatus.CONFIRMED in statuses:
            # Часть подтверждена, часть отклонена -> пересчитываем сумму и ставим CHANGED
            order.total_price = round(
                sum(
                    float(item.price) * item.quantity
                    for item in order.order_items
                    if item.vendor_status == ItemVendorStatus.CONFIRMED
                ),
                2,
            )
            order.status = OrderStatus.CHANGED
        else:
            # Все позиции Rejected -> отменяем весь заказ
            order.total_price = 0.0
            order.status = OrderStatus.CANCELLED
