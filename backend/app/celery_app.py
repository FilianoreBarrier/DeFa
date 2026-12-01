from celery import Celery
from app.core.config import settings

celery = Celery(
    'app.celery_app',
    broker = settings.celery_broker_url,
    backend = settings.redis_url,
    include = ['app.tasks'],

)

celery.conf.update(
    task_serializer = 'json',
    accept_content = ['json'],
    result_serializer = 'json',
    timezone = 'UTC',
    enable_utc = True,
    broker_connection_retry_on_startup= True
)
