import re
from typing import List, Dict

class ResumeAnalyzer:
    def __init__(self):
        self.skills_keywords = [
            'python', 'java', 'javascript', 'sql', 'html', 'css', 
            'react', 'angular', 'node.js', 'django', 'flask',
            'machine learning', 'data analysis', 'aws', 'docker', 'git'
        ]
    
    def analyze_resume(self, resume_path: str, required_skills: str, eligibility_criteria: str) -> float:
        """
        Analyze resume and return match score (0-1)
        """
        # For now, return a placeholder score
        # In production, implement actual resume parsing
        return 0.75
    
    def extract_skills(self, text: str) -> List[str]:
        """Extract skills from text"""
        found_skills = []
        text_lower = text.lower()
        
        for skill in self.skills_keywords:
            if skill in text_lower:
                found_skills.append(skill)
        
        return found_skills