from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import require_seller, get_current_user
from app.core.database import get_db
from app.schemas.user import UserResponse
from app.services.product_service import ProductService
from app.schemas.product import ProductListResponse, ProductResponse, ProductCreate
from app.models.user.user import User
from app.schemas.product import ProductListResponse, ProductResponse, ProductCreate, ProductUpdate

router = APIRouter(prefix="/products", tags=['products'])


@router.get("/", response_model=ProductListResponse, status_code=status.HTTP_200_OK)
async def get_products(db: AsyncSession = Depends(get_db)):
    service = ProductService(db)
    return await service.get_all_products()

@router.get("/my", response_model=ProductListResponse, status_code=status.HTTP_200_OK)
async def get_my_products(
    db: AsyncSession = Depends(get_db),
    seller: UserResponse = Depends(require_seller), # или current_user: User = Depends(get_current_user)
):
    service = ProductService(db)
    return await service.get_products_by_owner(seller.id)

@router.patch("/{product_id}", response_model=ProductResponse, status_code=status.HTTP_200_OK)
async def update_product(
    product_id: int,
    product_data: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    seller: UserResponse = Depends(require_seller),
):
    service = ProductService(db)
    return await service.update_product(product_id, product_data, seller.id)

@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    product_data: ProductCreate,
    db: AsyncSession = Depends(get_db),
    seller: UserResponse = Depends(require_seller),
  # только продавец
):
    service = ProductService(db)
    return await service.create_product(product_data, seller.id)

@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(product_id:int,
                         db: AsyncSession = Depends(get_db),
                         seller:UserResponse = Depends(require_seller)
                         ):
    service = ProductService(db)
    await service.delete_product(product_id,seller.id)

@router.get("/{product_id}", response_model=ProductResponse, status_code=status.HTTP_200_OK)
async def get_product_by_id(product_id: int, db: AsyncSession = Depends(get_db)):
    service = ProductService(db)
    return await service.get_product_by_id(product_id)


@router.get(
    "/category/{category_id}",
    response_model=ProductListResponse,
    status_code=status.HTTP_200_OK,
)
async def get_products_by_category(category_id: int, db: AsyncSession = Depends(get_db)):
    service = ProductService(db)
    return await service.get_product_by_category(category_id)
