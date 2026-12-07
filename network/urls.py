from django.urls import path

from . import views

# Paths have no trailing slash (e.g. /nodes).
urlpatterns = [
    path('nodes', views.NodeListCreateView.as_view(), name='nodes'),
    path('nodes/<int:pk>', views.NodeDetailView.as_view(), name='node-detail'),
    path('edges', views.EdgeListCreateView.as_view(), name='edges'),
    path('edges/<int:pk>', views.EdgeDetailView.as_view(), name='edge-detail'),
    path('routes/shortest', views.ShortestRouteView.as_view(), name='route-shortest'),
    path('routes/history', views.RouteHistoryView.as_view(), name='route-history'),
]
