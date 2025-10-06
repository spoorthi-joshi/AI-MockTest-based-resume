from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
import json

User = get_user_model()

class ResumeData(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    original_filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    parsed_content = models.TextField()
    extracted_skills = models.JSONField(default=list)
    extracted_experience = models.TextField(blank=True)
    extracted_education = models.TextField(blank=True)
    job_role = models.CharField(max_length=200, blank=True)
    experience_years = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.email} - {self.original_filename}"

class TestSession(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('mcq_initial_in_progress', 'Initial MCQ In Progress'),
        ('mcq_initial_failed', 'Initial MCQ Failed'),
        ('mcq_advanced_in_progress', 'Advanced MCQ In Progress'),
        ('completed', 'Completed'),
        ('expired', 'Expired'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    resume_data = models.ForeignKey(ResumeData, on_delete=models.CASCADE)
    session_id = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending') # Increased max_length
    
    # Tracking for Initial MCQ (30 Questions)
    total_initial_questions = models.IntegerField(default=30)
    initial_score_percentage = models.FloatField(default=0.0)
    
    # Tracking for Advanced MCQ (20 Questions)
    total_advanced_questions = models.IntegerField(default=20)
    advanced_score_percentage = models.FloatField(default=0.0)
    
    current_question_number = models.IntegerField(default=1)     # Unified question tracker
    is_advanced_section = models.BooleanField(default=False)     # Flag to know which section is active
    
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    time_limit_minutes = models.IntegerField(default=40) # 40 minutes total (e.g., 20+20)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.email} - Session {self.session_id} ({self.get_status_display()})"
    
    @property
    def is_expired(self):
        active_statuses = ['mcq_initial_in_progress', 'mcq_advanced_in_progress']
        if self.started_at and self.status in active_statuses:
            time_elapsed = timezone.now() - self.started_at
            return time_elapsed.total_seconds() > (self.time_limit_minutes * 60)
        return False

    @property
    def initial_passed(self):
        # NEW REQUIREMENT: 50.0% correct to pass the initial stage.
        return self.initial_score_percentage >= 50.0

class Question(models.Model):
    DIFFICULTY_CHOICES = [
        ('easy', 'Easy'),
        ('medium', 'Medium'),
        ('hard', 'Hard'),
    ]
    
    test_session = models.ForeignKey(TestSession, on_delete=models.CASCADE, related_name='questions')
    question_number = models.IntegerField()
    question_text = models.TextField()
    option_a = models.CharField(max_length=500)
    option_b = models.CharField(max_length=500)
    option_c = models.CharField(max_length=500)
    option_d = models.CharField(max_length=500)
    correct_answer = models.CharField(max_length=1, choices=[('a', 'A'), ('b', 'B'), ('c', 'C'), ('d', 'D')])
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, default='medium')
    explanation = models.TextField(blank=True)
    skill_category = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['test_session', 'question_number']
        ordering = ['question_number']
    
    def __str__(self):
        return f"Q{self.question_number}: {self.question_text[:50]}..."

class UserAnswer(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_answer = models.CharField(max_length=1, choices=[('a', 'A'), ('b', 'B'), ('c', 'C'), ('d', 'D')])
    is_correct = models.BooleanField()
    time_taken_seconds = models.IntegerField(default=0)
    answered_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'question']
    
    def __str__(self):
        return f"{self.user.email} - Q{self.question.question_number} - {'✓' if self.is_correct else '✗'}"

class TestResult(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    test_session = models.OneToOneField(TestSession, on_delete=models.CASCADE)
    total_questions = models.IntegerField()
    correct_answers = models.IntegerField()
    wrong_answers = models.IntegerField()
    
    # New score fields to replace single score_percentage
    initial_score_percentage = models.FloatField(default=0.0)
    advanced_score_percentage = models.FloatField(default=0.0)
    score_percentage = models.FloatField() # Main overall score for history/compatibility
    
    total_time_taken = models.IntegerField()  # in seconds
    performance_level = models.CharField(max_length=20)
    detailed_analysis = models.JSONField(default=dict)
    recommendations = models.TextField(blank=True)
    strengths = models.JSONField(default=list)
    weaknesses = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.email} - Overall {self.score_percentage}% ({self.performance_level})"
    
    @property
    def grade(self):
        # Grading based on average performance across both stages
        combined_score = (self.initial_score_percentage * self.test_session.total_initial_questions + 
                          self.advanced_score_percentage * self.test_session.total_advanced_questions) / (self.test_session.total_initial_questions + self.test_session.total_advanced_questions)
                          
        if combined_score >= 90:
            return 'A+'
        elif combined_score >= 80:
            return 'A'
        elif combined_score >= 70:
            return 'B'
        elif combined_score >= 60:
            return 'C'
        elif combined_score >= 50:
            return 'D'
        else:
            return 'F'