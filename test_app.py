#!/usr/bin/env python
"""
Test script to verify the upload functionality works correctly.
"""
import os
import sys
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mockcoder_project.settings')
django.setup()

from main.utils import FileProcessor
from main.services import gemini_service

def test_file_processing():
    """Test file processing utilities"""
    print("Testing file processing utilities...")
    
    # Test allowed file extension checking
    assert FileProcessor.is_allowed_file("resume.pdf") == True
    assert FileProcessor.is_allowed_file("resume.docx") == True
    assert FileProcessor.is_allowed_file("resume.doc") == True
    assert FileProcessor.is_allowed_file("resume.txt") == False
    print("✓ File extension validation works")
    
    # Test text cleaning
    dirty_text = "  Line 1  \n\n  Line 2  \n\n\n  Line 3  \n  "
    clean_text = FileProcessor.clean_text(dirty_text)
    expected = "Line 1\nLine 2\nLine 3"
    assert clean_text == expected
    print("✓ Text cleaning works")

def test_gemini_service():
    """Test Gemini API service"""
    print("\nTesting Gemini API service...")
    
    # Test with sample resume text
    sample_resume = """
    John Doe
    Software Engineer
    
    Experience:
    - 3 years at TechCorp as Python Developer
    - Built web applications using Django and Flask
    
    Education:
    - Bachelor's in Computer Science from XYZ University
    
    Skills:
    - Python, Django, Flask, JavaScript, HTML, CSS
    - Database: PostgreSQL, MySQL
    - Cloud: AWS, Docker
    """
    
    try:
        parsed_data = gemini_service.parse_resume(sample_resume)
        print("✓ Resume parsing successful")
        print(f"  - Skills found: {len(parsed_data.get('skills', []))}")
        print(f"  - Job role: {parsed_data.get('job_role', 'N/A')}")
        print(f"  - Experience years: {parsed_data.get('experience_years', 0)}")
        
        # Test question generation
        questions = gemini_service.generate_mcq_questions(parsed_data, 3)
        print(f"✓ Question generation successful: {len(questions)} questions")
        
    except Exception as e:
        print(f"✗ Gemini API test failed: {str(e)}")
        print("  This might be due to API key or connectivity issues")

if __name__ == "__main__":
    print("🧪 Running MockCoder Application Tests")
    print("=" * 50)
    
    test_file_processing()
    test_gemini_service()
    
    print("\n✅ All tests completed!")