from django.urls import path

from .views import CourseDetailView, CourseListCreateView, SectionListView

urlpatterns = [
    path("sections/", SectionListView.as_view(), name="sections-list"),
    path("courses/", CourseListCreateView.as_view(), name="courses-list"),
    path("courses/<int:pk>/", CourseDetailView.as_view(), name="courses-detail"),
]
