from typing import List, Dict

class RecommendationSystem:
    def __init__(self):
        self.applications = []
    
    def add_application(self, application):
        """Add application to system"""
        self.applications.append(application)
    
    def get_recommendations(self, job_id: int, top_n: int = 10) -> List[Dict]:
        """
        Get top recommendations for a job
        """
        # For now, return empty list
        # In production, implement recommendation algorithm
        return []