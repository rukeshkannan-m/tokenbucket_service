from celery import shared_task
from .services import consume_token

@shared_task(bind=True)
def execute_single_token(self, device_id):
    success, bucket = consume_token(device_id)

    if bucket is None:
        return {
            "device_id": device_id,
            "status": "DEVICE_NOT_FOUND"
        }

    return {
        "device_id": device_id,
        "success": success,
        "tokens_left": bucket.tokens,
        "retry_after": bucket.retry_after
    }


#FIRE 100 REQUESTS TASK
@shared_task
def fire_100_requests(device_id):
    results = []
    for i in range(100):
        task = execute_single_token.delay(device_id)
        results.append(task.id)
    return results