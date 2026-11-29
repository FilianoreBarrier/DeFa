from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '4e8dc0d29d0c'
down_revision: Union[str, Sequence[str], None] = 'cbf8b11c11de'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.execute("ALTER TYPE orderstatus ADD VALUE IF NOT EXISTS 'CHANGED'")

    # 2. Создаём новый enum itemvendorstatus
    itemvendorstatus = postgresql.ENUM('PENDING', 'CONFIRMED', 'REJECTED', name='itemvendorstatus')
    itemvendorstatus.create(op.get_bind(), checkfirst=True)

    # 3. Добавляем колонки в существующие таблицы
    op.add_column(
        'order_items',
        sa.Column('vendor_status', itemvendorstatus, server_default='PENDING', nullable=False)
    )
    op.create_index(op.f('ix_order_items_vendor_status'), 'order_items', ['vendor_status'], unique=False)
    op.add_column('orders', sa.Column('confirmation_deadline', sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column('orders', 'confirmation_deadline')
    op.drop_index(op.f('ix_order_items_vendor_status'), table_name='order_items')
    op.drop_column('order_items', 'vendor_status')

    itemvendorstatus = postgresql.ENUM('PENDING', 'CONFIRMED', 'REJECTED', name='itemvendorstatus')
    itemvendorstatus.drop(op.get_bind(), checkfirst=True)
