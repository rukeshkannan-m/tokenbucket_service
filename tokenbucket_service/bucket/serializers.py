from rest_framework import serializers
from .models import TokenBucket


class BaseDeviceValidationSerializer(serializers.Serializer):
    """
    Shared validation logic for Create and Update
    """

    rate_limit = serializers.IntegerField(required=False)
    refill_duration = serializers.IntegerField(required=False)
    tokens = serializers.IntegerField(required=False)

    def validate_rate_limit(self, value):
        if value > 1000:
            raise serializers.ValidationError(
                "Rate limit cannot exceed 1000"
            )
        return value

    def validate(self, data):
        rate_limit = data.get("rate_limit")
        tokens = data.get("tokens")

        device = self.context.get("device")
        if rate_limit is None and device is not None:
            rate_limit = device.rate_limit

        if tokens is not None:
            if tokens > 1000:
                raise serializers.ValidationError(
                    "Tokens cannot exceed 1000"
                )
            if rate_limit is not None and tokens > rate_limit:
                raise serializers.ValidationError(
                    "Tokens cannot be greater than rate limit"
                )

        return data


class CreateDeviceSerializer(BaseDeviceValidationSerializer):
    """
    Serializer used for POST /createDevice/
    """

    device_id = serializers.CharField(
        required=True,
        help_text="Unique device identifier"
    )

    rate_limit = serializers.IntegerField(
        required=False,
        default=1,
        help_text="Tokens per refill window (max 1000)"
    )

    refill_duration = serializers.IntegerField(
        required=False,
        default=60,
        help_text="Refill duration in seconds"
    )

    tokens = serializers.IntegerField(
        required=False,
        help_text="Initial tokens (<= rate_limit, max 1000)"
    )

    last_token_timestamp = serializers.DateTimeField(
        required=False
    )


class UpdateDeviceSerializer(BaseDeviceValidationSerializer):
    """
    Serializer used for PUT /updateDevice/
    """
    pass


class ListAllDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TokenBucket
        fields = [
            "device_id",
            "rate_limit",
            "refill_duration",
            "tokens",
            "retry_after",
            "last_token_timestamp",
        ]