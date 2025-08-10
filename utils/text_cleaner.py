import re
import string
from typing import List, Dict, Any
from utils.logger import logger

class TextCleaner:
    """Text preprocessing and cleaning utility"""
    
    def __init__(self):
        self.stop_patterns = [
            r'\b(um|uh|ah|er|hmm)\b',  # Filler words
            r'\b(like|you know|basically|actually)\b',  # Casual words
            r'[^\w\s\.\,\!\?\:\;\-\(\)\[\]]'  # Special characters except basic punctuation
        ]
        
        self.business_keywords = [
            'strategy', 'revenue', 'growth', 'market', 'customer', 'product',
            'technology', 'innovation', 'digital', 'data', 'analytics',
            'performance', 'metrics', 'roi', 'investment', 'competitive',
            'roadmap', 'vision', 'mission', 'objectives', 'goals'
        ]
    
    def clean_for_presentation(self, text: str) -> str:
        """Clean text for professional presentation use"""
        try:
            # Basic cleaning
            cleaned = self._basic_clean(text)
            
            # Professional tone adjustments
            cleaned = self._professionalize_tone(cleaned)
            
            # Format for readability
            cleaned = self._format_for_slides(cleaned)
            
            logger.debug(f"Cleaned text: {len(text)} -> {len(cleaned)} characters")
            return cleaned
            
        except Exception as e:
            logger.error(f"Error cleaning text: {str(e)}")
            return text
    
    def extract_key_points(self, text: str, max_points: int = 8) -> List[str]:
        """Extract key bullet points from text"""
        try:
            # Split into sentences
            sentences = self._split_sentences(text)
            
            # Score sentences by business relevance
            scored_sentences = self._score_sentences(sentences)
            
            # Select top sentences
            key_points = []
            for sentence, score in sorted(scored_sentences, key=lambda x: x[1], reverse=True)[:max_points]:
                cleaned_point = self._format_bullet_point(sentence)
                if cleaned_point and len(cleaned_point) > 10:
                    key_points.append(cleaned_point)
            
            logger.info(f"Extracted {len(key_points)} key points from text")
            return key_points
            
        except Exception as e:
            logger.error(f"Error extracting key points: {str(e)}")
            return [text[:200] + "..." if len(text) > 200 else text]
    
    def create_slide_title(self, text: str) -> str:
        """Generate a professional slide title from text"""
        try:
            # Extract meaningful phrases
            words = text.split()[:10]  # First 10 words
            
            # Remove common words
            meaningful_words = []
            skip_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
            
            for word in words:
                clean_word = re.sub(r'[^\w]', '', word.lower())
                if clean_word not in skip_words and len(clean_word) > 2:
                    meaningful_words.append(word.title())
            
            # Create title
            if meaningful_words:
                title = ' '.join(meaningful_words[:5])
                if len(title) > 50:
                    title = title[:50] + "..."
                return title
            else:
                return "Key Information"
                
        except Exception as e:
            logger.error(f"Error creating slide title: {str(e)}")
            return "Presentation Content"
    
    def _basic_clean(self, text: str) -> str:
        """Basic text cleaning"""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove special characters (keep basic punctuation)
        text = re.sub(r'[^\w\s\.\,\!\?\:\;\-\(\)\[\]\"\'%$]', '', text)
        
        # Fix common formatting issues
        text = re.sub(r'\.{2,}', '...', text)  # Multiple periods
        text = re.sub(r'\!{2,}', '!', text)    # Multiple exclamations
        text = re.sub(r'\?{2,}', '?', text)    # Multiple questions
        
        return text.strip()
    
    def _professionalize_tone(self, text: str) -> str:
        """Adjust text for professional tone"""
        # Replace casual contractions
        contractions = {
            "don't": "do not",
            "won't": "will not",
            "can't": "cannot",
            "shouldn't": "should not",
            "wouldn't": "would not",
            "couldn't": "could not",
            "isn't": "is not",
            "aren't": "are not",
            "wasn't": "was not",
            "weren't": "were not",
            "hasn't": "has not",
            "haven't": "have not",
            "hadn't": "had not",
            "doesn't": "does not",
            "didn't": "did not"
        }
        
        for contraction, expansion in contractions.items():
            text = re.sub(r'\b' + re.escape(contraction) + r'\b', expansion, text, flags=re.IGNORECASE)
        
        # Remove filler words
        for pattern in self.stop_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
        
        # Clean up extra spaces
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()
    
    def _format_for_slides(self, text: str) -> str:
        """Format text appropriately for slide content"""
        # Ensure proper sentence capitalization
        sentences = text.split('. ')
        formatted_sentences = []
        
        for sentence in sentences:
            sentence = sentence.strip()
            if sentence:
                # Capitalize first letter
                sentence = sentence[0].upper() + sentence[1:] if len(sentence) > 1 else sentence.upper()
                formatted_sentences.append(sentence)
        
        return '. '.join(formatted_sentences)
    
    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences"""
        # Use regex to split on sentence boundaries
        sentences = re.split(r'[.!?]+', text)
        
        # Clean and filter sentences
        clean_sentences = []
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) > 15 and len(sentence) < 200:  # Reasonable sentence length
                clean_sentences.append(sentence)
        
        return clean_sentences
    
    def _score_sentences(self, sentences: List[str]) -> List[tuple]:
        """Score sentences by business relevance"""
        scored = []
        
        for sentence in sentences:
            score = 0
            sentence_lower = sentence.lower()
            
            # Score based on business keywords
            for keyword in self.business_keywords:
                if keyword in sentence_lower:
                    score += 2
            
            # Score based on sentence structure
            if any(word in sentence_lower for word in ['will', 'should', 'must', 'enable', 'deliver']):
                score += 1
            
            # Score based on numbers/metrics
            if re.search(r'\d+[%$]?', sentence):
                score += 1
            
            # Penalize very short or very long sentences
            if len(sentence) < 20 or len(sentence) > 150:
                score -= 1
            
            scored.append((sentence, score))
        
        return scored
    
    def _format_bullet_point(self, sentence: str) -> str:
        """Format a sentence as a professional bullet point"""
        # Remove leading/trailing whitespace
        point = sentence.strip()
        
        # Ensure it starts with capital letter
        if point:
            point = point[0].upper() + point[1:] if len(point) > 1 else point.upper()
        
        # Ensure it doesn't end with period (for bullet points)
        if point.endswith('.'):
            point = point[:-1]
        
        # Limit length for slide readability
        if len(point) > 120:
            point = point[:117] + "..."
        
        return point
    
    def extract_title_keywords(self, text: str) -> List[str]:
        """Extract keywords suitable for slide titles"""
        # Find capitalized words and business terms
        words = re.findall(r'\b[A-Z][a-z]+\b|\b(?:' + '|'.join(self.business_keywords) + r')\b', text, re.IGNORECASE)
        
        # Remove duplicates and common words
        unique_words = []
        seen = set()
        common_words = {'The', 'This', 'That', 'With', 'For', 'And', 'But', 'Or'}
        
        for word in words:
            if word.title() not in seen and word.title() not in common_words:
                unique_words.append(word.title())
                seen.add(word.title())
        
        return unique_words[:10]  # Return top 10 keywords