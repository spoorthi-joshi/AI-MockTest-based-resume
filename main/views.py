from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.core.paginator import Paginator
import uuid
import os
import json
from .models import ResumeData, TestSession, Question, UserAnswer, TestResult
from .services import gemini_service
from .utils import FileProcessor
from .forms import ResumeUploadForm, TestAnswerForm

def home(request):
    """Home page view"""
    context = {
        'page_title': 'MockCoder - AI-Powered Interview Assistant'
    }
    return render(request, 'main/home.html', context)

@login_required
def dashboard(request):
    """User dashboard showing overview of tests and results"""
    user_resumes = ResumeData.objects.filter(user=request.user).order_by('-created_at')
    recent_tests = TestSession.objects.filter(user=request.user).order_by('-created_at')[:5]
    test_results = TestResult.objects.filter(user=request.user).order_by('-created_at')[:5]
    
    context = {
        'page_title': 'Dashboard',
        'user_resumes': user_resumes,
        'recent_tests': recent_tests,
        'test_results': test_results,
        'total_tests': TestSession.objects.filter(user=request.user).count(),
        # Check for completed initial tests
        'completed_tests': TestSession.objects.filter(user=request.user, status='completed').count(),
    }
    return render(request, 'main/dashboard.html', context)

@login_required
def upload_resume(request):
    """Handle resume upload and parsing (remains the same)"""
    # ... (upload and parsing logic remains the same) ...
    if request.method == 'POST':
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            resume_file = form.cleaned_data['resume_file']
            
            # Validate file
            if not FileProcessor.is_allowed_file(resume_file.name):
                messages.error(request, 'Invalid file type. Please upload PDF or DOCX files only.')
                return render(request, 'main/upload_resume.html', {'form': form})
            
            if not FileProcessor.validate_file_size(resume_file):
                messages.error(request, 'File too large. Maximum size is 10MB.')
                return render(request, 'main/upload_resume.html', {'form': form})
            
            try:
                # Save file temporarily to process
                temp_path = os.path.join('media', 'temp', resume_file.name)
                os.makedirs(os.path.dirname(temp_path), exist_ok=True)
                
                with open(temp_path, 'wb+') as destination:
                    for chunk in resume_file.chunks():
                        destination.write(chunk)
                
                # Extract text from file
                extracted_text = FileProcessor.extract_text_from_file(temp_path, resume_file.name)
                cleaned_text = FileProcessor.clean_text(extracted_text)
                
                if not cleaned_text:
                    messages.error(request, 'Could not extract text from the file. Please try a different file.')
                    os.remove(temp_path)
                    return render(request, 'main/upload_resume.html', {'form': form})
                
                # Parse resume using Gemini API
                parsed_data = gemini_service.parse_resume(cleaned_text)
                
                # Save to database
                resume_data = ResumeData.objects.create(
                    user=request.user,
                    original_filename=resume_file.name,
                    file_path=temp_path,
                    parsed_content=cleaned_text,
                    extracted_skills=parsed_data.get('skills', []),
                    extracted_experience=parsed_data.get('experience', ''),
                    extracted_education=parsed_data.get('education', ''),
                    job_role=parsed_data.get('job_role', ''),
                    experience_years=parsed_data.get('experience_years', 0)
                )
                
                # Update user profile
                try:
                    profile = request.user.userprofile
                    if not profile.skills:
                        profile.skills = ', '.join(parsed_data.get('skills', []))
                    if not profile.experience_years:
                        profile.experience_years = parsed_data.get('experience_years', 0)
                    if not profile.education:
                        profile.education = parsed_data.get('education', '')
                    profile.parsed_resume_data = parsed_data
                    profile.save()
                except:
                    pass
                
                messages.success(request, 'Resume uploaded and parsed successfully!')
                return redirect('main:resume_analysis', resume_id=resume_data.id)
                
            except Exception as e:
                messages.error(request, f'Error processing resume: {str(e)}')
                if os.path.exists(temp_path):
                    os.remove(temp_path)
    else:
        form = ResumeUploadForm()
    
    return render(request, 'main/upload_resume.html', {'form': form, 'page_title': 'Upload Resume'})

@login_required
def resume_analysis(request, resume_id):
    """Display resume analysis and option to start test (remains the same)"""
    resume_data = get_object_or_404(ResumeData, id=resume_id, user=request.user)
    
    context = {
        'page_title': 'Resume Analysis',
        'resume_data': resume_data,
        'skills': resume_data.extracted_skills,
        'can_start_test': True
    }
    # Will use the modified resume_analysis.html
    return render(request, 'main/resume_analysis.html', context)

@login_required
def start_test(request, resume_id):
    """Start a new Initial MCQ test (30 Questions)"""
    resume_data = get_object_or_404(ResumeData, id=resume_id, user=request.user)
    
    # Check if there's an ongoing test
    ongoing_test = TestSession.objects.filter(
        user=request.user,
        resume_data=resume_data,
        status__in=['pending', 'mcq_initial_in_progress', 'mcq_advanced_in_progress'] # Updated statuses
    ).first()
    
    if ongoing_test:
        messages.info(request, f'You have an ongoing test. Status: {ongoing_test.get_status_display()}.')
        if ongoing_test.status in ['pending', 'mcq_initial_in_progress']:
            return redirect('main:take_test', session_id=ongoing_test.session_id)
        elif ongoing_test.status == 'mcq_advanced_in_progress':
            return redirect('main:take_advanced_mcq', session_id=ongoing_test.session_id)
    
    try:
        # Create new test session
        session_id = str(uuid.uuid4())
        test_session = TestSession.objects.create(
            user=request.user,
            resume_data=resume_data,
            session_id=session_id,
            status='pending',
            total_initial_questions=30, 
            total_advanced_questions=20, 
            time_limit_minutes=40 
        )
        
        # Generate 30 Initial questions
        resume_parsed_data = {
            'skills': resume_data.extracted_skills,
            'job_role': resume_data.job_role,
            'experience_years': resume_data.experience_years,
            'education': resume_data.extracted_education
        }
        
        questions_data = gemini_service.generate_mcq_questions(resume_parsed_data, 30, 'General') 
        
        # Save questions to database
        for q_data in questions_data:
            Question.objects.create(
                test_session=test_session,
                question_number=q_data['question_number'],
                question_text=q_data['question_text'],
                option_a=q_data['option_a'],
                option_b=q_data['option_b'],
                option_c=q_data['option_c'],
                option_d=q_data['option_d'],
                correct_answer=q_data['correct_answer'],
                difficulty=q_data['difficulty'],
                explanation=q_data['explanation'],
                # Tag skill category to identify stage
                skill_category=q_data['skill_category'] + " (Initial)" 
            )
        
        messages.success(request, 'Initial test generated! 30 questions in 40 minutes.')
        return redirect('main:take_test', session_id=session_id)
        
    except Exception as e:
        messages.error(request, f'Error generating test: {str(e)}')
        return redirect('main:resume_analysis', resume_id=resume_data.id)

@login_required
def take_test(request, session_id):
    """Initial MCQ Test taking interface (Question 1 to 30)"""
    test_session = get_object_or_404(TestSession, session_id=session_id, user=request.user)
    
    if test_session.status == 'mcq_advanced_in_progress':
        return redirect('main:take_advanced_mcq', session_id=session_id)
        
    if test_session.status not in ['pending', 'mcq_initial_in_progress']:
        messages.error(request, 'Test is not in the Initial MCQ phase or has been completed/failed.')
        return redirect('main:dashboard')

    # Check if test is expired
    if test_session.is_expired:
        test_session.status = 'expired'
        test_session.save()
        messages.error(request, 'Test session has expired.')
        return redirect('main:dashboard')
    
    # Start test if not started
    if test_session.status == 'pending':
        test_session.status = 'mcq_initial_in_progress' 
        test_session.started_at = timezone.now()
        test_session.save()
    
    # Filter questions for the INITIAL stage
    questions = test_session.questions.filter(skill_category__endswith='(Initial)').order_by('question_number')
    
    # Check if all questions are answered/viewed
    if test_session.current_question_number > len(questions):
        return redirect('main:complete_initial_mcq', session_id=session_id)
        
    current_question = questions[test_session.current_question_number - 1]
    
    # Get user's answer for current question if exists
    user_answer = UserAnswer.objects.filter(
        user=request.user,
        question=current_question
    ).first()
    
    if request.method == 'POST':
        form = TestAnswerForm(request.POST)
        if form.is_valid():
            selected_answer = form.cleaned_data['selected_answer']
            time_taken = int(form.cleaned_data.get('time_taken', 0))
            
            # Save or update answer
            is_correct = selected_answer == current_question.correct_answer
            
            UserAnswer.objects.update_or_create(
                user=request.user,
                question=current_question,
                defaults={
                    'selected_answer': selected_answer,
                    'is_correct': is_correct,
                    'time_taken_seconds': time_taken
                }
            )
            
            # Move to next question
            test_session.current_question_number += 1
            test_session.save()
            
            return redirect('main:take_test', session_id=session_id)
    else:
        initial_data = {}
        if user_answer:
            initial_data['selected_answer'] = user_answer.selected_answer
        form = TestAnswerForm(initial=initial_data)
    
    # Calculate time remaining
    time_elapsed = 0
    if test_session.started_at:
        time_elapsed = (timezone.now() - test_session.started_at).total_seconds()
    
    time_remaining = max(0, (test_session.time_limit_minutes * 60) - time_elapsed)
    
    context = {
        'page_title': f'Initial Question {test_session.current_question_number}',
        'test_session': test_session,
        'current_question': current_question,
        'form': form,
        'question_number': test_session.current_question_number,
        'total_questions': len(questions),
        'remaining_questions': len(questions) - test_session.current_question_number,
        'progress_percentage': round((test_session.current_question_number / len(questions)) * 100),
        'time_remaining': int(time_remaining),
        'user_answer': user_answer
    }
    
    return render(request, 'main/take_test.html', context)


@login_required
def complete_initial_mcq(request, session_id):
    """Calculate Initial MCQ score and redirect based on 50% success."""
    test_session = get_object_or_404(TestSession, session_id=session_id, user=request.user)
    
    if test_session.status == 'mcq_advanced_in_progress':
        return redirect('main:take_advanced_mcq', session_id=session_id)
        
    if test_session.status not in ['mcq_initial_in_progress', 'expired']:
        messages.error(request, 'Initial MCQ session not active or already failed.')
        return redirect('main:dashboard')

    questions = test_session.questions.filter(skill_category__endswith='(Initial)')
    user_answers = UserAnswer.objects.filter(
        user=request.user,
        question__in=questions
    )
    
    correct_count = user_answers.filter(is_correct=True).count()
    total_questions = questions.count() 
    score_percentage = (correct_count / total_questions) * 100 if total_questions > 0 else 0
    
    # Define the new pass threshold (50% of 30 questions = 15 correct answers)
    PASS_THRESHOLD_CORRECT_COUNT = 15
    
    # Save score to session
    test_session.initial_score_percentage = score_percentage
    test_session.save()

    # Check the new passing requirement (50%)
    if correct_count >= PASS_THRESHOLD_CORRECT_COUNT:
        # SUCCESS: Move to Advanced MCQ Stage
        
        # 1. Generate Advanced questions (20 Programming/Coding MCQs)
        resume_parsed_data = {
            'skills': test_session.resume_data.extracted_skills,
            'job_role': test_session.resume_data.job_role,
            'experience_years': test_session.resume_data.experience_years
        }
        
        advanced_questions_data = gemini_service.generate_mcq_questions(resume_parsed_data, 20, 'Advanced-Coding') 
        
        # 2. Save Advanced questions
        # THE FIX: Start numbering the Advanced questions after the Initial questions (30 + 1 = 31)
        start_number = test_session.total_initial_questions + 1

        for i, q_data in enumerate(advanced_questions_data):
            Question.objects.create(
                test_session=test_session,
                question_number=start_number + i, # Use unique numbering
                question_text=q_data['question_text'],
                option_a=q_data['option_a'],
                option_b=q_data['option_b'],
                option_c=q_data['option_c'],
                option_d=q_data['option_d'],
                correct_answer=q_data['correct_answer'],
                difficulty=q_data['difficulty'],
                explanation=q_data['explanation'],
                skill_category=q_data['skill_category'] + " (Advanced)" # Mark stage
            )
        
        # 3. Update Status and Redirect
        test_session.status = 'mcq_advanced_in_progress'
        test_session.is_advanced_section = True
        test_session.current_question_number = 1 # Reset question counter for the new section (1 of 20)
        test_session.save()
        
        messages.success(request, f'Initial MCQ Passed! Score: {correct_count}/{total_questions} (50% required). Proceed to the Advanced Programming MCQ.')
        return redirect('main:take_advanced_mcq', session_id=session_id)
    else:
        # FAILURE: Mark failed and redirect to dashboard
        test_session.status = 'mcq_initial_failed'
        test_session.save()
        messages.error(request, f'Initial MCQ Failed! Score: {correct_count}/{total_questions}. You needed **{PASS_THRESHOLD_CORRECT_COUNT}** correct answers (50%) to proceed. Please start a new test.')
        return redirect('main:dashboard')


@login_required
def take_advanced_mcq(request, session_id):
    """Advanced MCQ Test taking interface (Question 1 to 20)"""
    test_session = get_object_or_404(TestSession, session_id=session_id, user=request.user)
    
    if test_session.status != 'mcq_advanced_in_progress':
        messages.error(request, 'Advanced MCQ session not active. Did you pass the initial stage?')
        return redirect('main:dashboard')

    # Check if test is expired
    if test_session.is_expired:
        test_session.status = 'expired'
        test_session.save()
        messages.error(request, 'Test session has expired.')
        return redirect('main:dashboard')
    
    # Filter questions for the ADVANCED stage
    questions = test_session.questions.filter(skill_category__endswith='(Advanced)').order_by('question_number')
    
    # Check if all questions are answered/viewed
    if test_session.current_question_number > len(questions):
        return redirect('main:complete_test', session_id=session_id)
        
    current_question = questions[test_session.current_question_number - 1]
    
    # Get user's answer for current question if exists
    user_answer = UserAnswer.objects.filter(
        user=request.user,
        question=current_question
    ).first()

    if request.method == 'POST':
        form = TestAnswerForm(request.POST)
        if form.is_valid():
            selected_answer = form.cleaned_data['selected_answer']
            time_taken = int(form.cleaned_data.get('time_taken', 0))
            
            # Save or update answer
            is_correct = selected_answer == current_question.correct_answer
            
            UserAnswer.objects.update_or_create(
                user=request.user,
                question=current_question,
                defaults={
                    'selected_answer': selected_answer,
                    'is_correct': is_correct,
                    'time_taken_seconds': time_taken
                }
            )
            
            # Move to next question
            test_session.current_question_number += 1
            test_session.save()
            
            return redirect('main:take_advanced_mcq', session_id=session_id)
    else:
        initial_data = {}
        if user_answer:
            initial_data['selected_answer'] = user_answer.selected_answer
        form = TestAnswerForm(initial=initial_data)
        
    # Calculate time remaining
    time_elapsed = 0
    if test_session.started_at:
        time_elapsed = (timezone.now() - test_session.started_at).total_seconds()
    
    time_remaining = max(0, (test_session.time_limit_minutes * 60) - time_elapsed)

    context = {
        'page_title': f'Advanced Question {test_session.current_question_number}',
        'test_session': test_session,
        'current_question': current_question,
        'form': form,
        'question_number': test_session.current_question_number,
        'total_questions': len(questions),
        'remaining_questions': len(questions) - test_session.current_question_number,
        'progress_percentage': round((test_session.current_question_number / len(questions)) * 100),
        'time_remaining': int(time_remaining),
        'user_answer': user_answer
    }
    
    # Use the same template: take_test.html
    return render(request, 'main/take_test.html', context)


@login_required
def complete_test(request, session_id):
    """Finalize overall assessment and save TestResult."""
    test_session = get_object_or_404(TestSession, session_id=session_id, user=request.user)
    
    # If still in Initial phase, push to Initial completion view
    if test_session.status == 'mcq_initial_in_progress':
        return redirect('main:complete_initial_mcq', session_id=session_id)

    if test_session.status != 'mcq_advanced_in_progress':
        messages.error(request, 'Assessment is not in a finalizable state.')
        return redirect('main:dashboard')

    # Mark test as completed
    test_session.status = 'completed'
    test_session.completed_at = timezone.now()
    
    # 1. Calculate Advanced MCQ Results and save to session
    advanced_questions = test_session.questions.filter(skill_category__endswith='(Advanced)')
    advanced_user_answers = UserAnswer.objects.filter(
        user=request.user,
        question__in=advanced_questions
    )
    advanced_correct_count = advanced_user_answers.filter(is_correct=True).count()
    advanced_total_questions = advanced_questions.count()
    advanced_score_percentage = (advanced_correct_count / advanced_total_questions) * 100 if advanced_total_questions > 0 else 0
    test_session.advanced_score_percentage = advanced_score_percentage
    test_session.save()
    
    # 2. Calculate Combined/Overall Results
    total_questions_combined = test_session.total_initial_questions + test_session.total_advanced_questions
    
    # Fetch answers for INITIAL stage to get total correct/time
    initial_questions = test_session.questions.filter(skill_category__endswith='(Initial)')
    initial_user_answers = UserAnswer.objects.filter(
        user=request.user,
        question__in=initial_questions
    )
    initial_correct_count = initial_user_answers.filter(is_correct=True).count()
    
    correct_count_combined = initial_correct_count + advanced_correct_count
    
    # Overall score for history/display purposes
    overall_score_percentage = (correct_count_combined / total_questions_combined) * 100 
    
    all_user_answers = initial_user_answers | advanced_user_answers
    total_time_taken = sum(answer.time_taken_seconds for answer in all_user_answers)

    # 3. Prepare data for Gemini analysis (Using all questions for overall analysis)
    answers_data = []
    questions_data = []
    
    for answer in all_user_answers:
        answers_data.append({
            'question_number': answer.question.question_number,
            'is_correct': answer.is_correct,
            'time_taken_seconds': answer.time_taken_seconds
        })
    
    for question in test_session.questions.all():
        questions_data.append({
            'question_number': question.question_number,
            'question_text': question.question_text,
            'skill_category': question.skill_category,
            'difficulty': question.difficulty
        })
    
    resume_data = {
        'skills': test_session.resume_data.extracted_skills,
        'job_role': test_session.resume_data.job_role,
        'experience_years': test_session.resume_data.experience_years
    }
    
    analysis = gemini_service.analyze_test_results(answers_data, questions_data, resume_data)
    
    # 4. Create final TestResult
    test_result = TestResult.objects.create(
        user=request.user,
        test_session=test_session,
        total_questions=total_questions_combined,
        correct_answers=correct_count_combined,
        wrong_answers=total_questions_combined - correct_count_combined,
        
        score_percentage=overall_score_percentage, # Main overall score
        initial_score_percentage=test_session.initial_score_percentage,
        advanced_score_percentage=advanced_score_percentage,
        
        total_time_taken=total_time_taken,
        performance_level=analysis['performance_level'],
        detailed_analysis=analysis,
        recommendations=analysis.get('recommendations', ''),
        strengths=analysis.get('strengths', []),
        weaknesses=analysis.get('weaknesses', []),
    )
    
    messages.success(request, 'Assessment completed successfully! Review your results.')
    return redirect('main:test_result', result_id=test_result.id)

@login_required
def test_result(request, result_id):
    """Display detailed test results (UPDATED for two stages)"""
    test_result = get_object_or_404(TestResult, id=result_id, user=request.user)
    
    # Get all user answers, ordered by question number/category
    user_answers = UserAnswer.objects.filter(
        user=request.user,
        question__test_session=test_result.test_session
    ).select_related('question').order_by('question__skill_category', 'question__question_number')
    
    context = {
        'page_title': 'Test Results',
        'test_result': test_result,
        'user_answers': user_answers,
        'analysis': test_result.detailed_analysis,
        # Use the updated property from the model, which now reflects 50% threshold
        'initial_passed': test_result.test_session.initial_passed
    }
    
    # Will use the modified test_result.html
    return render(request, 'main/test_result.html', context)

@login_required
def test_history(request):
    """Display user's test history (remains the same, but displays overall score)"""
    test_results = TestResult.objects.filter(user=request.user).order_by('-created_at')
    
    paginator = Paginator(test_results, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_title': 'Test History',
        'page_obj': page_obj
    }
    
    # Will use the modified test_history.html
    return render(request, 'main/test_history.html', context)

@login_required
def upload_resume_debug(request):
    """Debug version of upload resume (remains the same)"""
    if request.method == 'POST':
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            messages.success(request, 'Form is valid! File processing would happen here.')
        else:
            messages.error(request, 'Form validation failed.')
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field}: {error}')
    else:
        form = ResumeUploadForm()
    
    return render(request, 'main/upload_resume_debug.html', {'form': form, 'page_title': 'Upload Resume - Debug'})
