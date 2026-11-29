from sqlalchemy.orm import joinedload, selectinload

from app.models.product import Product
from app.schemas.product import ProductCreate

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

class ProductRepository:
    def __init__(self, db: AsyncSession):
        self.db =db

    async def get_all(self) -> list[Product]:
            stmt = select(Product).options(joinedload(Product.category))
            result = await self.db.scalars(stmt)
            return list(result.all())

    async def get_by_id(self, id: int) -> Product | None:
        # category подгружаем сразу: ProductResponse её требует,
        # а ленивая загрузка в async падает с MissingGreenlet
        stmt = (
            select(Product)
            .options(joinedload(Product.category))
            .where(Product.id == id)
            .execution_options(populate_existing=True)
        )
        return await self.db.scalar(stmt)

    async def get_by_category(self, category_id: int) -> list[Product]:
        stmt = (
            select(Product)
            .options(joinedload(Product.category))
            .where(Product.category_id == category_id)


        )
        result = await self.db.scalars(stmt)
        return list(result.all())

    async def get_by_name(self, name:str) -> Product|None:
        stmt = (
                    select(Product)
                    .options(joinedload(Product.category))
                    .where(Product.name == name)
                )
        return await self.db.scalar(stmt)

    async def get_by_owner_id(self, owner_id: int) -> list[Product]:
        stmt = (
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.owner_id == owner_id)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, product_data: ProductCreate, owner_id:int) -> Product:
        db_product = Product(**product_data.model_dump(), owner_id = owner_id)
        self.db.add(db_product)
        await self.db.commit()
        # перечитываем вместе с category, чтобы ответ можно было сериализовать
        return await self.get_by_id(db_product.id)

    async def update(self, product: Product, changes: dict) -> Product:
        for key, value in changes.items():
            setattr(product, key, value)
        await self.db.commit()
        # populate_existing в get_by_id перечитает и category
        return await self.get_by_id(product.id)

    async def delete(self, product_id: int) -> bool:
        product = await self.get_by_id(product_id)
        if not product:
            return False
        try:
            await self.db.delete(product)
            await self.db.commit()
            return True
        except IntegrityError:
            await self.db.rollback()
            raise



    async def get_multiple_by_ids(self, product_ids: list[int]) -> list[Product]:
        if not product_ids:
            return []
        stmt = select(Product).where(Product.id.in_(product_ids))
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
