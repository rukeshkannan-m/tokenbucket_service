from django.urls import path
from . import views

urlpatterns = [
    path("createDevice/", views.create_device),         # POST
    path("getToken/<str:device_id>/", views.get_token_api),    # GET
    #path("consume/<str:device_id>/", views.consume_api),       # CONSUME
    path("retryAfter/<str:device_id>/", views.retry_after_api),# RETRYAFTER
    path("updateDevice/<str:device_id>/", views.update_device),# PUT
    path("clear/<str:device_id>/", views.clear_bucket),        # CLEAR
    path("delete/<str:device_id>/", views.delete_bucket),      # DELETE
    path("listAllDevices/", views.list_all_devices),             # LIST ALL DEVICES
    
    #NEW ASYNC ENDPOINTS
    #path("getTokenAsync/<str:device_id>/", views.get_token_async),
    #path("taskResult/<str:task_id>/", views.get_task_result),

]