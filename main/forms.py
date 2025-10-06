from django import forms
from .models import ResumeData

class ResumeUploadForm(forms.Form):
    resume_file = forms.FileField(
        label='Upload Resume',
        help_text='Upload your resume in PDF or DOCX format (Max: 10MB)',
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.pdf,.docx,.doc'
        })
    )
    
    def clean_resume_file(self):
        resume_file = self.cleaned_data.get('resume_file')
        
        if resume_file:
            # Check file extension
            allowed_extensions = ['.pdf', '.docx', '.doc']
            file_extension = resume_file.name.lower().split('.')[-1]
            if f'.{file_extension}' not in allowed_extensions:
                raise forms.ValidationError('Only PDF and DOCX files are allowed.')
            
            # Check file size (10MB limit)
            if resume_file.size > 10 * 1024 * 1024:
                raise forms.ValidationError('File size cannot exceed 10MB.')
        
        return resume_file

class TestAnswerForm(forms.Form):
    ANSWER_CHOICES = [
        ('a', 'A'),
        ('b', 'B'),
        ('c', 'C'),
        ('d', 'D'),
    ]
    
    selected_answer = forms.ChoiceField(
        choices=ANSWER_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        required=True
    )
    
    time_taken = forms.IntegerField(
        widget=forms.HiddenInput(),
        required=False
    )