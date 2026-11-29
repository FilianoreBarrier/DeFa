from __future__ import annotations
from enum import Enum
from sqlalchemy import ForeignKey, Enum as SQLEnum
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from app.models.order.order import Order
from app.models.product.product import Product
from sqlalchemy.orm import relationship, mapped_column, Mapped
from app.core.database import Base

class ItemVendorStatus(str, Enum):
    PENDING = "Pending"       # Ожидает ответа продавца
    CONFIRMED = "Confirmed"   # Продавец подтвердил наличие
    REJECTED = "Rejected"     # Нет в наличии или истекли 40 минут

class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(primary_key=True,index=True)
    order_id:Mapped[int]= mapped_column(ForeignKey("orders.id",ondelete="CASCADE"),index=True)
    product_id:Mapped[int]= mapped_column(ForeignKey("products.id"),index=True)
    quantity: Mapped[int] = mapped_column()
    price:Mapped[float] = mapped_column()

    product: Mapped["Product"] = relationship()
    order:Mapped["Order"] = relationship(back_populates='order_items')
    vendor_status: Mapped[ItemVendorStatus] = mapped_column(
        SQLEnum(ItemVendorStatus),
        default=ItemVendorStatus.PENDING,
        index=True,
    )

    def __repr__(self):
        return f"<OrderItem {self.id}>"
