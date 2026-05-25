from django.utils import timezone
from django.db import transaction
from .models import TokenBucket

def get_token(device_id):
    try:
        with transaction.atomic():
            bucket = TokenBucket.objects.select_for_update().get(device_id=device_id)

            now = timezone.now()

            #Refill if needed
            if bucket.last_token_timestamp:
                elapsed = int((now - bucket.last_token_timestamp).total_seconds())
                if elapsed >= bucket.refill_duration:
                    bucket.tokens = bucket.rate_limit
                    bucket.retry_after = 0

            #No tokens left
            if bucket.tokens <= 0:
                elapsed = int((now - bucket.last_token_timestamp).total_seconds())
                bucket.retry_after = max(bucket.refill_duration - elapsed, 0)
                bucket.save()
                return {
                    "token": 0,
                    "state": "EXHAUSTED",
                    "tokens_left": 0,
                    "retry_after": bucket.retry_after
                }

            #Consume a token
            bucket.tokens -= 1
            bucket.last_token_timestamp = now
            bucket.save()

            #Last token case
            if bucket.tokens == 0:
                return {
                    "token": 1,
                    "state": "LAST_TOKEN",
                    "tokens_left": 0,
                    "retry_after": bucket.refill_duration
                }

            #Normal success
            return {
                "token": 1,
                "state": "SUCCESS",
                "tokens_left": bucket.tokens,
                "retry_after": 0
            }

    except TokenBucket.DoesNotExist:
        return {
            "token": -1,
            "state": "NOT_FOUND",
            "tokens_left": -1,
            "retry_after": -1
        }
