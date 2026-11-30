from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from app.models.order.order import OrderStatus
from app.models.order.order_item import ItemVendorStatus


class OrderBase(BaseModel):
    user_id: int


class OrderItemResponse(BaseModel):
    id: int
    order_id: int
    product_id: int
    price: float
    quantity: int
    vendor_status: ItemVendorStatus = ItemVendorStatus.PENDING

    model_config = ConfigDict(from_attributes=True)


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class VendorItemsDecision(BaseModel):
    decisions: dict[int, ItemVendorStatus] = Field(
        description="Словарь {order_item_id: Confirmed | Rejected}"
    )


class OrderResponse(OrderBase):
    id: int = Field(description="Unique order ID")
    created_at: datetime
    status: OrderStatus = Field(description="Current status of the order")
    total_price: float
    confirmation_deadline: Optional[datetime] = None
    ttl_seconds: Optional[int] = None
    order_items: list[OrderItemResponse]

    model_config = ConfigDict(from_attributes=True)


class OrderCreate(OrderBase):
    pass
