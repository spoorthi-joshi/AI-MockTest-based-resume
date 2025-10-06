from django.contrib import admin
from .models import ResumeData, TestSession, Question, UserAnswer, TestResult

@admin.register(ResumeData)
class ResumeDataAdmin(admin.ModelAdmin):
    list_display = ('user', 'original_filename', 'job_role', 'experience_years', 'created_at')
    list_filter = ('job_role', 'experience_years', 'created_at')
    search_fields = ('user__email', 'original_filename', 'job_role')
    readonly_fields = ('created_at',)

@admin.register(TestSession)
class TestSessionAdmin(admin.ModelAdmin):
    # UPDATED: Display new status and stage-specific question/score counts
    list_display = (
        'user', 
        'session_id', 
        'status', 
        'total_initial_questions',      # New field
        'initial_score_percentage',     # New field
        'total_advanced_questions',     # New field
        'advanced_score_percentage',    # New field
        'started_at', 
        'completed_at'
    )
    list_filter = ('status', 'created_at', 'started_at', 'completed_at')
    search_fields = ('user__email', 'session_id')
    readonly_fields = ('created_at',)

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('test_session', 'question_number', 'difficulty', 'skill_category', 'correct_answer')
    list_filter = ('difficulty', 'skill_category', 'correct_answer', 'created_at') 
    search_fields = ('question_text', 'skill_category')
    readonly_fields = ('created_at',)

@admin.register(UserAnswer)
class UserAnswerAdmin(admin.ModelAdmin):
    list_display = ('user', 'question', 'selected_answer', 'is_correct', 'time_taken_seconds', 'answered_at')
    list_filter = ('is_correct', 'answered_at')
    search_fields = ('user__email',)
    readonly_fields = ('answered_at',)

@admin.register(TestResult)
class TestResultAdmin(admin.ModelAdmin):
    # UPDATED: Display both stage scores in the list
    list_display = (
        'user', 
        'score_percentage',             # Overall (Combined Average)
        'initial_score_percentage',     # New field
        'advanced_score_percentage',    # New field
        'performance_level', 
        'grade', 
        'total_time_taken', 
        'created_at'
    )
    list_filter = ('performance_level', 'created_at')
    search_fields = ('user__email',)
    readonly_fields = ('created_at',)