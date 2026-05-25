from multiprocessing.pool import AsyncResult
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.utils import timezone
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .tasks import execute_single_token
from .models import TokenBucket
from .services import consume_token
from .serializers import CreateDeviceSerializer, ListAllDeviceSerializer

# CREATE DEVICE

@swagger_auto_schema(method="post", request_body=CreateDeviceSerializer)
@api_view(["POST"])
def create_device(request):
    serializer = CreateDeviceSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    obj, created = TokenBucket.objects.update_or_create(
        device_id=data["device_id"],
        defaults={
            "rate_limit": data.get("rate_limit", 1),
            "refill_duration": data.get("refill_duration", 60),
            "tokens": data.get("tokens", data.get("rate_limit", 1)),
            "retry_after": 0,
            "last_token_timestamp": None
        }
    )

    return Response({"created": created, "device": ListAllDeviceSerializer(obj).data})

# LIST ALL DEVICES (AUTO-REFILL FIXED ✅)

@api_view(["GET"])
def list_all_devices(request):
    devices = TokenBucket.objects.all()
    now_ts = timezone.now().timestamp()

    for bucket in devices:

        # CASE 1 — If timestamp missing & tokens < max → refill immediately
        if bucket.last_token_timestamp is None and bucket.tokens < bucket.rate_limit:
            bucket.tokens = bucket.rate_limit
            bucket.retry_after = 0
            bucket.save()
            continue

        # CASE 2 — Normal timestamp-based refill
        if bucket.last_token_timestamp:
            last = bucket.last_token_timestamp.timestamp()
            elapsed = now_ts - last

            if elapsed >= bucket.refill_duration:
                bucket.tokens = bucket.rate_limit
                bucket.retry_after = 0
                bucket.last_token_timestamp = None
                bucket.save()

    serializer = ListAllDeviceSerializer(devices, many=True)
    return Response(serializer.data)

# GET TOKEN
@api_view(["GET"])
def get_token_api(request, device_id):
    success, bucket = consume_token(device_id)
    if bucket is None:
        return Response({"token": -1, "retry_after": -1, "tokens_left": -1})

    if bucket.tokens > 0:
        return Response({
            "token": 1 if success else 0,
            "retry_after": 0,
            "tokens_left": bucket.tokens
        })

    now = timezone.now().timestamp()
    last = bucket.last_token_timestamp.timestamp()
    elapsed = int(now - last)
    retry_after = max(bucket.refill_duration - elapsed, 0)

    return Response({
        "token": 0,
        "retry_after": retry_after,
        "tokens_left": bucket.tokens
    })

# RETRY AFTER

@api_view(["GET"])
def retry_after_api(request, device_id):
    try:
        bucket = TokenBucket.objects.get(device_id=device_id)

        if bucket.tokens > 0:
            return Response({"retry_after": 0})

        if bucket.last_token_timestamp is None:
            return Response({"retry_after": 0})

        now = timezone.now().timestamp()
        last = bucket.last_token_timestamp.timestamp()
        elapsed = int(now - last)
        remaining = max(bucket.refill_duration - elapsed, 0)

        return Response({"retry_after": remaining})

    except TokenBucket.DoesNotExist:
        return Response({"retry_after": -1})

# UPDATE DEVICE (FIXED)

update_device_schema = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "device_id": openapi.Schema(type=openapi.TYPE_STRING),
        "rate_limit": openapi.Schema(type=openapi.TYPE_INTEGER),
        "refill_duration": openapi.Schema(type=openapi.TYPE_INTEGER),
        "tokens": openapi.Schema(type=openapi.TYPE_INTEGER)
    }
)

@swagger_auto_schema(method="put", request_body=update_device_schema)
@api_view(["PUT"])
def update_device(request, device_id):
    try:
        bucket = TokenBucket.objects.get(device_id=device_id)
    except TokenBucket.DoesNotExist:
        return Response({"detail": "Device not found"}, status=404)

    new_id = request.data.get("device_id")
    new_rate_limit = request.data.get("rate_limit", bucket.rate_limit)
    new_refill_duration = request.data.get("refill_duration", bucket.refill_duration)
    new_tokens = request.data.get("tokens", None)

    if new_id and new_id != device_id:
        if TokenBucket.objects.filter(device_id=new_id).exists():
            return Response({"error": "device_id exists"}, status=400)
        bucket.device_id = new_id

    # FIX: When rate_limit changes → tokens reset
    if new_rate_limit != bucket.rate_limit:
        bucket.rate_limit = new_rate_limit
        bucket.tokens = new_rate_limit
        bucket.retry_after = 0
        bucket.last_token_timestamp = None

    elif new_tokens is not None:
        bucket.tokens = new_tokens

    bucket.refill_duration = new_refill_duration
    bucket.save()

    return Response({"device": ListAllDeviceSerializer(bucket).data})

# CLEAR BUCKET

@api_view(["DELETE"])
def clear_bucket(request, device_id):
    try:
        bucket = TokenBucket.objects.get(device_id=device_id)
        bucket.tokens = bucket.rate_limit
        bucket.retry_after = 0
        bucket.last_token_timestamp = None
        bucket.save()
        return Response({"detail": "Bucket cleared"})
    except TokenBucket.DoesNotExist:
        return Response({"detail": "Device not found"}, status=404)

# DELETE BUCKET

@api_view(["DELETE"])
def delete_bucket(request, device_id):
    try:
        TokenBucket.objects.get(device_id=device_id).delete()
        return Response({"detail": "Device deleted"})
    except TokenBucket.DoesNotExist:
        return Response({"detail": "Device not found"}, status=404)
    

@api_view(["GET"])
def get_token_async(request, device_id):
    task = execute_single_token.delay(device_id)
    return Response({"task_id": task.id})


@api_view(["GET"])
def get_task_result(request, task_id):
    result = AsyncResult(task_id)
    if result.ready():
        return Response(result.result)
    return Response({"status": "PENDING"}, status=202)

# EXECUTE N TOKENS ASYNC

from .tasks import execute_single_token

@api_view(["POST"])
def execute_n_tokens_async(request):
    device_id = request.data.get("device_id")
    count = int(request.data.get("count", 0))

    if not device_id or count <= 0:
        return Response({"detail": "Invalid input"}, status=400)

    task_ids = []
    for _ in range(count):
        task = execute_single_token.delay(device_id)
        task_ids.append(task.id)

    return Response({
        "device_id": device_id,
        "requested": count,
        "tasks_created": len(task_ids),
        "task_ids": task_ids
    })