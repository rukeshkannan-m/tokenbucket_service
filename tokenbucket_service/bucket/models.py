from django.db import models

class TokenBucket(models.Model):
    device_id = models.CharField(max_length=100, unique=True)
    last_token_timestamp = models.DateTimeField(null=True, blank=True)
    rate_limit = models.IntegerField(default=1)
    refill_duration = models.IntegerField(default=60)
    retry_after = models.IntegerField(default=0)


    tokens = models.IntegerField(default=1)

    def __str__(self):
        return self.device_id