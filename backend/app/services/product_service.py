from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from sqlalchemy.exc import IntegrityError
from app.schemas.product import ProductResponse, ProductListResponse, ProductCreate, ProductUpdate
from app.repositories.product_repository import ProductRepository
from app.repositories.category_repository import CategoryRepository
from app.schemas.product import ProductResponse, ProductListResponse, ProductCreate
from app.core.exceptions import raise_product_not_found

class ProductService:
    def __init__(self, db: AsyncSession):
        self.product_repository = ProductRepository(db)
        self.category_repository = CategoryRepository(db)

    async def update_product(self, product_id: int, data: ProductUpdate, seller_id: int) -> ProductResponse:
        product = await self.product_repository.get_by_id(product_id)
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                detail=f"Product with id {product_id} not found")
        if product.owner_id != seller_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Нельзя изменить чужой товар")

        changes = data.model_dump(exclude_unset=True)
        for key in ("name", "price", "category_id"):   # эти поля не могут быть NULL
            if key in changes and changes[key] is None:
                changes.pop(key)

        if "category_id" in changes and changes["category_id"] != product.category_id:
            if not await self.category_repository.get_by_id(changes["category_id"]):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                                    detail=f"Category with id {changes['category_id']} does not exist")

        if "name" in changes and changes["name"] != product.name:
            existing = await self.product_repository.get_by_name(changes["name"])
            if existing and existing.id != product.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                    detail=f"Product with '{changes['name']}' already exists")

        updated = await self.product_repository.update(product, changes)
        return ProductResponse.model_validate(updated)

    async def get_all_products(self) -> ProductListResponse:
        products = await self.product_repository.get_all()
        return ProductListResponse.model_validate({"products": products, "total": len(products)})

    async def get_product_by_id(self, product_id: int) -> ProductResponse:
        product = await self.product_repository.get_by_id(product_id)
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Product with id {product_id} not found'
            )
        return ProductResponse.model_validate(product)

    async def get_product_by_category(self, category_id:int) -> ProductListResponse:
        category = await self.category_repository.get_by_id(category_id)
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Category with id {category_id} not found"
            )
        products = await self.product_repository.get_by_category(category_id)
        return ProductListResponse.model_validate({"products": products, "total": len(products)})


    async def create_product(self, product_data: ProductCreate, user_id:int) -> ProductResponse:
        category = await self.category_repository.get_by_id(product_data.category_id)
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Category with id {product_data.category_id} does not exist'
            )
        existing = await self.product_repository.get_by_name(product_data.name)

        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Product with '{product_data.name}' already exists"
            )
        product = await self.product_repository.create(product_data, owner_id=user_id)
        return ProductResponse.model_validate(product)

    async def get_products_by_owner(self, owner_id: int) -> ProductListResponse:
        products = await self.product_repository.get_by_owner_id(owner_id)
        return ProductListResponse.model_validate({"products": products, "total": len(products)})

    async def delete_product(self, product_id: int, seller_id: int) -> None:
        product = await self.product_repository.get_by_id(product_id)
        if not product:
            raise_product_not_found(product_id)
        if product.owner_id != seller_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to delete this product",
            )
        try:
            await self.product_repository.delete(product_id)
        except IntegrityError:
            await self.product_repository.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Нельзя удалить товар, который уже присутствует в заказах",
            )



    async def get_batch_products_by_ids(self, ids: List[int]) -> List[ProductResponse]:
        if not ids:
            return []
        products = await self.product_repository.get_multiple_by_ids(ids)
        return [ProductResponse.model_validate(prod) for prod in products]
