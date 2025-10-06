from django.urls import path
from . import views

app_name = 'main'

urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('upload-resume/', views.upload_resume, name='upload_resume'),
    path('upload-resume-debug/', views.upload_resume_debug, name='upload_resume_debug'),
    path('resume-analysis/<int:resume_id>/', views.resume_analysis, name='resume_analysis'),
    path('start-test/<int:resume_id>/', views.start_test, name='start_test'),
    
    # Initial MCQ Section (30 Questions)
    path('test/<str:session_id>/', views.take_test, name='take_test'),
    path('complete-initial-mcq/<str:session_id>/', views.complete_initial_mcq, name='complete_initial_mcq'), # NEW
    
    # Advanced MCQ Section (20 Questions)
    path('advanced-mcq/<str:session_id>/', views.take_advanced_mcq, name='take_advanced_mcq'), # NEW
    
    path('complete-test/<str:session_id>/', views.complete_test, name='complete_test'),
    path('result/<int:result_id>/', views.test_result, name='test_result'),
    path('history/', views.test_history, name='test_history'),
]