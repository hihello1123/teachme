from django.urls import path

from . import views


app_name = "learning"

urlpatterns = [
    path("", views.home, name="home"),
    path("subjects/", views.subject_list, name="subject_list"),
    path("subjects/<int:subject_id>/topics/", views.topic_list, name="topic_list"),
    path("topics/<int:topic_id>/start/", views.start_session, name="start_session"),
    path("sessions/", views.session_list, name="session_list"),
    path("sessions/<int:session_id>/", views.session_detail, name="session_detail"),
    path("sessions/<int:session_id>/messages/", views.add_message, name="add_message"),
    path("sessions/<int:session_id>/complete/", views.complete_session, name="complete_session"),
    path("sessions/<int:session_id>/delete/", views.delete_session, name="delete_session"),
    path("reports/<int:report_id>/", views.report_detail, name="report_detail"),
]
