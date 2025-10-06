import os
import tempfile
from docx import Document
import PyPDF2
from PIL import Image
import magic
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class FileProcessor:
    """Handle file processing for resume uploads"""
    
    ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.doc'}
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    
    @staticmethod
    def is_allowed_file(filename: str) -> bool:
        """Check if file extension is allowed"""
        return any(filename.lower().endswith(ext) for ext in FileProcessor.ALLOWED_EXTENSIONS)
    
    @staticmethod
    def validate_file_size(file) -> bool:
        """Check if file size is within limits"""
        if hasattr(file, 'size'):
            return file.size <= FileProcessor.MAX_FILE_SIZE
        return True
    
    @staticmethod
    def extract_text_from_pdf(file_path: str) -> str:
        """Extract text from PDF file"""
        try:
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
            return ""
    
    @staticmethod
    def extract_text_from_docx(file_path: str) -> str:
        """Extract text from DOCX file"""
        try:
            doc = Document(file_path)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from DOCX: {str(e)}")
            return ""
    
    @staticmethod
    def extract_text_from_file(file_path: str, filename: str) -> str:
        """Extract text from file based on extension"""
        if filename.lower().endswith('.pdf'):
            return FileProcessor.extract_text_from_pdf(file_path)
        elif filename.lower().endswith(('.docx', '.doc')):
            return FileProcessor.extract_text_from_docx(file_path)
        else:
            logger.error(f"Unsupported file type: {filename}")
            return ""
    
    @staticmethod
    def clean_text(text: str) -> str:
        """Clean extracted text"""
        if not text:
            return ""
        
        # Remove extra whitespace and normalize
        lines = []
        for line in text.split('\n'):
            line = line.strip()
            if line:
                lines.append(line)
        
        return '\n'.join(lines)
    
    @staticmethod
    def get_file_info(file_path: str) -> dict:
        """Get file information"""
        try:
            stat = os.stat(file_path)
            file_size = stat.st_size
            
            # Try to get MIME type
            try:
                mime_type = magic.from_file(file_path, mime=True)
            except:
                mime_type = 'application/octet-stream'
            
            return {
                'file_size': file_size,
                'mime_type': mime_type,
                'created_at': stat.st_ctime,
                'modified_at': stat.st_mtime
            }
        except Exception as e:
            logger.error(f"Error getting file info: {str(e)}")
            return {
                'file_size': 0,
                'mime_type': 'unknown',
                'created_at': 0,
                'modified_at': 0
            }