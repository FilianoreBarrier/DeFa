from pydantic import Field, BaseModel, ConfigDict
from datetime import datetime
from typing import Optional
from .category import CategoryResponse


class ProductBase(BaseModel):
    name: str = Field(min_length=5, max_length=200, description="Product name")
    description: Optional[str] = Field(None, description="Product description")
    price: float = Field( gt=0, lt=1000000, description="Product price (must be greater than 0)")
    category_id: int = Field( description="Category ID")
    image_url: Optional[str] = Field(None, description="Product image URL")


class ProductCreate(ProductBase):
    pass

class ProductResponse(ProductBase):
    id: int = Field(description="Unique product ID")
    created_at: datetime
    category: CategoryResponse = Field( description="Product category details")
    model_config = ConfigDict(from_attributes=True)

class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=5, max_length=200)
    description: Optional[str] = None
    price: Optional[float] = Field(None, gt=0, lt=1000000)
    category_id: Optional[int] = None
    image_url: Optional[str] = None

class ProductListResponse(BaseModel):
    products: list[ProductResponse]
    total: int = Field( description="Total number of products")
    model_config = ConfigDict(from_attributes=True)
