from __future__ import annotations
from datetime import datetime
from typing import TYPE_CHECKING
from sqlalchemy.orm import relationship, mapped_column, Mapped
if TYPE_CHECKING:
    from app.models.product.category import Category
    from app.models.user.user import User
from sqlalchemy import (Text, ForeignKey)
from sqlalchemy.sql import func
from app.core.database import Base


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True,index=True)
    name: Mapped[str] = mapped_column(index=True)
    description: Mapped[str|None] = mapped_column(Text)
    price: Mapped[float] = mapped_column()
    image_url:Mapped[str|None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")

    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id",ondelete = "CASCADE"), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id",ondelete ="CASCADE"), index=True)

    owner_user: Mapped["User"] = relationship(back_populates="owner_products")
    category: Mapped["Category"] = relationship(back_populates='products')

    def __repr__(self):
        return f'<Product(id={self.id},name = "{self.name}",price ={self.price})>'
