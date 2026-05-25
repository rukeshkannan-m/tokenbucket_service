from django.db import transaction
from django.utils import timezone
from .models import TokenBucket

def consume_token(device_id):
    try:
        with transaction.atomic():
            bucket = TokenBucket.objects.select_for_update().get(device_id=device_id)
            now = timezone.now()

            #DO NOT refill here – refill happens in list_all_devices()
            if bucket.tokens <= 0:
                bucket.retry_after = bucket.refill_duration
                bucket.save()
                return False, bucket

            #Consume EXACTLY ONE token
            bucket.tokens -= 1
            bucket.last_token_timestamp = now
            bucket.retry_after = 0
            bucket.save()

            return True, bucket

    except TokenBucket.DoesNotExist:
        return None, None
