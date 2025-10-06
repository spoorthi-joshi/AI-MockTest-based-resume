import google.generativeai as genai
from django.conf import settings
import json
import logging
from typing import Dict, List, Optional
import re

# Configure Gemini API
genai.configure(api_key=settings.GEMINI_API_KEY)

logger = logging.getLogger(__name__)

class GeminiService:
    def __init__(self):
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
    
    def parse_resume(self, resume_text: str) -> Dict:
        """
        Parse resume text and extract structured information using Gemini API
        """
        prompt = f"""
        Analyze the following resume text and extract structured information in JSON format.
        Extract the following information:
        - skills: array of technical and soft skills
        - experience_years: total years of experience (number)
        - job_role: primary job role/title
        - education: educational background
        - experience: work experience details
        - certifications: any certifications mentioned
        - projects: notable projects mentioned
        
        Resume Text:
        {resume_text}
        
        Return ONLY a valid JSON object with the above structure. Do not include any explanatory text.
        """
        
        try:
            response = self.model.generate_content(prompt)
            
            # Clean the response text
            response_text = response.text.strip()
            
            # Remove markdown code blocks if present
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            # Parse JSON
            parsed_data = json.loads(response_text.strip())
            
            # Validate and set defaults
            parsed_data.setdefault('skills', [])
            parsed_data.setdefault('experience_years', 0)
            parsed_data.setdefault('job_role', 'Not specified')
            parsed_data.setdefault('education', 'Not specified')
            parsed_data.setdefault('experience', 'Not specified')
            parsed_data.setdefault('certifications', [])
            parsed_data.setdefault('projects', [])
            
            return parsed_data
            
        except Exception as e:
            logger.error(f"Error parsing resume: {str(e)}")
            return {
                'skills': [],
                'experience_years': 0,
                'job_role': 'Error parsing',
                'education': 'Error parsing',
                'experience': 'Error parsing',
                'certifications': [],
                'projects': []
            }
    
    def generate_mcq_questions(self, resume_data: Dict, num_questions: int, theme: str = 'General') -> List[Dict]:
        """
        Generate MCQ questions based on resume data using Gemini API
        (Updated signature for two stages)
        """
        skills = ', '.join(resume_data.get('skills', []))
        job_role = resume_data.get('job_role', 'General')
        experience_years = resume_data.get('experience_years', 0)
        
        # Adjust prompt based on theme
        theme_instruction = ""
        if theme == 'Advanced-Coding':
            theme_instruction = "These questions MUST focus heavily on advanced programming concepts, data structures, algorithms, complexity, and best coding practices related to the skills provided."
        
        prompt = f"""
        Generate {num_questions} multiple choice questions for a technical interview based on the following candidate profile:
        
        Job Role: {job_role}
        Skills: {skills}
        Experience: {experience_years} years
        
        {theme_instruction}
        
        Create questions that test:
        1. Technical knowledge relevant to their skills
        2. Problem-solving abilities
        3. Best practices in their field
        4. Scenario-based questions
        
        For each question, provide:
        - question_text: The main question
        - option_a, option_b, option_c, option_d: Four options
        - correct_answer: The letter of the correct answer (a, b, c, or d)
        - explanation: Why the correct answer is right
        - difficulty: easy, medium, or hard
        - skill_category: Which skill this question tests
        
        Return a JSON array of {num_questions} question objects. Make sure questions are relevant and challenging.
        Return ONLY the JSON array, no explanatory text.
        """
        
        try:
            response = self.model.generate_content(prompt)
            response_text = response.text.strip()
            
            # Clean the response text
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            questions = json.loads(response_text.strip())
            
            # Validate questions
            validated_questions = []
            for i, q in enumerate(questions[:num_questions]):
                validated_q = {
                    'question_number': i + 1,
                    'question_text': q.get('question_text', f'Sample question {i+1}'),
                    'option_a': q.get('option_a', 'Option A'),
                    'option_b': q.get('option_b', 'Option B'),
                    'option_c': q.get('option_c', 'Option C'),
                    'option_d': q.get('option_d', 'Option D'),
                    'correct_answer': q.get('correct_answer', 'a').lower(),
                    'explanation': q.get('explanation', 'No explanation provided'),
                    'difficulty': q.get('difficulty', 'medium'),
                    'skill_category': q.get('skill_category', 'General')
                }
                validated_questions.append(validated_q)
            
            return validated_questions
            
        except Exception as e:
            logger.error(f"Error generating questions: {str(e)}")
            # Return default questions as fallback
            return self._get_default_questions(num_questions, job_role, theme)

    def analyze_test_results(self, user_answers: List[Dict], questions: List[Dict], resume_data: Dict) -> Dict:
        """
        Analyze test results and provide detailed feedback using Gemini API
        """
        correct_count = sum(1 for answer in user_answers if answer['is_correct'])
        total_questions = len(questions)
        score_percentage = (correct_count / total_questions) * 100
        
        # Prepare data for analysis
        performance_data = {
            'score_percentage': score_percentage,
            'correct_answers': correct_count,
            'total_questions': total_questions,
            'questions_analysis': []
        }
        
        for answer in user_answers:
            # Safely find the question data
            question = next((q for q in questions if q['question_number'] == answer['question_number']), None)
            
            # If question is found, proceed
            if question:
                performance_data['questions_analysis'].append({
                    'question': question['question_text'],
                    'skill_category': question['skill_category'],
                    'difficulty': question['difficulty'],
                    'correct': answer['is_correct'],
                    'time_taken': answer.get('time_taken_seconds', 0)
                })
        
        # NOTE: Using performance_data['questions_analysis'] for prompt construction
        
        prompt = f"""
        Analyze the following test performance and provide detailed feedback:
        
        Candidate Profile:
        - Job Role: {resume_data.get('job_role', 'Not specified')}
        - Skills: {', '.join(resume_data.get('skills', []))}
        - Experience: {resume_data.get('experience_years', 0)} years
        
        Test Results:
        - Score: {score_percentage:.1f}%
        - Correct Answers: {correct_count}/{total_questions}
        
        Question-wise Performance:
        {json.dumps(performance_data['questions_analysis'], indent=2)}
        
        Provide analysis in JSON format with:
        - performance_level: "Excellent" (90-100%), "Good" (70-89%), "Average" (50-69%), or "Poor" (<50%)
        - strengths: array of identified strengths
        - weaknesses: array of areas for improvement
        - recommendations: detailed recommendations for improvement
        - skill_analysis: analysis by skill category
        
        Return ONLY the JSON object, no explanatory text.
        """
        
        try:
            response = self.model.generate_content(prompt)
            response_text = response.text.strip()
            
            # Clean the response text
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            analysis = json.loads(response_text.strip())
            
            # Set defaults
            analysis.setdefault('performance_level', self._get_performance_level(score_percentage))
            analysis.setdefault('strengths', [])
            analysis.setdefault('weaknesses', [])
            analysis.setdefault('recommendations', 'Keep practicing and focus on weak areas.')
            analysis.setdefault('skill_analysis', {})
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing results: {str(e)}")
            return {
                'performance_level': self._get_performance_level(score_percentage),
                'strengths': ['Completed the test'],
                'weaknesses': ['Need more practice'],
                'recommendations': 'Keep practicing and focus on improving your weak areas.',
                'skill_analysis': {}
            }
    
    def _get_performance_level(self, score_percentage: float) -> str:
        """Get performance level based on score percentage"""
        if score_percentage >= 90:
            return 'Excellent'
        elif score_percentage >= 70:
            return 'Good'
        elif score_percentage >= 50:
            return 'Average'
        else:
            return 'Poor'
    
    def _get_default_questions(self, num_questions: int, job_role: str, theme: str) -> List[Dict]:
        """Fallback default questions"""
        base_category = 'General Programming' if theme == 'General' else 'Advanced Coding'
        
        default_questions = [
            {
                'question_number': 1,
                'question_text': 'What is the main purpose of version control systems?',
                'option_a': 'To compile code',
                'option_b': 'To track changes in code over time',
                'option_c': 'To run tests',
                'option_d': 'To deploy applications',
                'correct_answer': 'b',
                'explanation': 'Version control systems track changes in code over time and allow collaboration.',
                'difficulty': 'easy',
                'skill_category': base_category
            },
            {
                'question_number': 2,
                'question_text': 'Which of the following is NOT a programming paradigm?',
                'option_a': 'Object-Oriented Programming',
                'option_b': 'Functional Programming',
                'option_c': 'Database Programming',
                'option_d': 'Procedural Programming',
                'correct_answer': 'c',
                'explanation': 'Database Programming is not a programming paradigm but a domain.',
                'difficulty': 'medium',
                'skill_category': base_category
            }
        ]
        
        while len(default_questions) < num_questions:
            default_questions.append({
                'question_number': len(default_questions) + 1,
                'question_text': f'Sample question {len(default_questions) + 1} for {job_role} ({theme})',
                'option_a': 'Option A',
                'option_b': 'Option B',
                'option_c': 'Option C',
                'option_d': 'Option D',
                'correct_answer': 'a',
                'explanation': 'This is a sample question.',
                'difficulty': 'medium',
                'skill_category': base_category
            })
        
        return default_questions[:num_questions]

# Create a singleton instance
gemini_service = GeminiService()