from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import RedirectView
from django.views.static import serve
from locations import views as loc_views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='locations:map', permanent=False), name='home'),
    path('sw.js', loc_views.service_worker_view, name='service_worker'),
    path('admin/', admin.site.urls),
    
    path('locations/', include('locations.urls', namespace='locations')),
    
    path('login/', loc_views.login_view, name='login'),
    path('logout/', loc_views.logout_view, name='logout'),
    path('register/', loc_views.register_view, name='register'),
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)