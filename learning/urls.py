from django.urls import path

from . import views


app_name = "learning"

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("signup/submit/", views.signup_submit, name="signup_submit"),
    path("verify/", views.verification_notice, name="verification_notice"),
    path("verify/resend/", views.resend_verification, name="resend_verification"),
    path("verify/<uuid:token>/", views.verify_email, name="verify_email"),
    path("login/", views.login_view, name="login"),
    path("login/submit/", views.login_submit, name="login_submit"),
    path("logout/", views.logout_view, name="logout"),
    path("preferences/persona/", views.persona_preferences, name="persona_preferences"),
    path("projects/", views.project_list, name="project_list"),
    path("projects/new/", views.project_create, name="project_create"),
    path("projects/create/", views.project_create_submit, name="project_create_submit"),
    path("projects/<int:project_id>/", views.project_detail, name="project_detail"),
    path("projects/<int:project_id>/sessions/start/", views.project_start_session, name="project_start_session"),
    path("projects/<int:project_id>/materials/upload/", views.project_material_upload, name="project_material_upload"),
    path("projects/<int:project_id>/materials/<int:material_id>/delete/", views.project_material_delete, name="project_material_delete"),
    path("materials/", views.material_list, name="material_list"),
    path("materials/upload/", views.material_upload, name="material_upload"),
    path("materials/<int:material_id>/delete/", views.material_delete, name="material_delete"),
    path("sessions/", views.session_list, name="session_list"),
    path("sessions/<int:session_id>/", views.session_detail, name="session_detail"),
    path("sessions/<int:session_id>/messages/", views.add_message, name="add_message"),
    path("sessions/<int:session_id>/reports/", views.session_reports, name="session_reports"),
    path("sessions/<int:session_id>/reports/create/", views.create_report, name="create_report"),
    path("sessions/<int:session_id>/complete/", views.complete_session, name="complete_session"),
    path("sessions/<int:session_id>/delete/", views.delete_session, name="delete_session"),
    path("reports/<int:report_id>/", views.report_detail, name="report_detail"),
]
