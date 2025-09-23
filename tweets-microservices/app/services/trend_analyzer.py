"""Trend analyzer service with telecom keyword detection and scoring."""

import re
import math
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set, Tuple
from collections import Counter, defaultdict
import structlog

from ..config import settings
from ..models import TweetData, TrendingTopic


logger = structlog.get_logger(__name__)


class TrendAnalyzer:
    """Service for analyzing tweet trends with telecom-specific features."""
    
    def __init__(self):
        # Load telecom keywords from settings
        self.telecom_keywords = [kw.lower() for kw in settings.telecom_keywords]
        self.boost_multiplier = settings.telecom_boost_multiplier
        
        # Advanced telecom keyword categorization
        self.primary_telecom_keywords = {
            "5g", "nokia", "embb", "urllc", "mmtc", "ran", "core network",
            "network slicing", "edge computing", "private network", "lte", "4g"
        }
        
        self.secondary_telecom_keywords = {
            "telecommunications", "wireless", "mobile network", "carrier",
            "operator", "infrastructure", "broadband", "fiber", "backhaul",
            "spectrum", "baseband", "antenna", "cell tower", "iot"
        }
        
        # Weight factors for scoring
        self.engagement_weights = {
            'like_count': 1.0,
            'retweet_count': 2.0,
            'reply_count': 1.5,
            'quote_count': 1.8
        }
        
        # Time decay factor (newer tweets get higher scores)
        self.time_decay_hours = 24
        
        # Minimum thresholds
        self.min_tweets_for_trending = 3
        self.min_engagement_threshold = 1
    
    def _normalize_text(self, text: str) -> str:
        """Normalize text for keyword matching."""
        return re.sub(r'[^\w\s#@]', ' ', text.lower()).strip()
    
    def _extract_hashtags(self, text: str) -> Set[str]:
        """Extract hashtags from tweet text."""
        hashtag_pattern = r'#(\w+)'
        hashtags = re.findall(hashtag_pattern, text.lower())
        return set(hashtags)
    
    def _extract_mentions(self, text: str) -> Set[str]:
        """Extract mentions from tweet text."""
        mention_pattern = r'@(\w+)'
        mentions = re.findall(mention_pattern, text.lower())
        return set(mentions)
    
    def _detect_telecom_keywords(self, text: str) -> Tuple[List[str], bool, bool]:
        """
        Detect telecom keywords in text.
        
        Returns:
            Tuple of (detected_keywords, is_primary_telecom, is_secondary_telecom)
        """
        normalized_text = self._normalize_text(text)
        detected_keywords = []
        is_primary = False
        is_secondary = False
        
        # Check for primary telecom keywords
        for keyword in self.primary_telecom_keywords:
            if keyword in normalized_text:
                detected_keywords.append(keyword)
                is_primary = True
        
        # Check for secondary telecom keywords
        for keyword in self.secondary_telecom_keywords:
            if keyword in normalized_text:
                detected_keywords.append(keyword)
                is_secondary = True
        
        return detected_keywords, is_primary, is_secondary
    
    def _calculate_time_decay_factor(self, created_at: datetime) -> float:
        """Calculate time decay factor for tweet recency."""
        now = datetime.utcnow()
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=None)
        if now.tzinfo is not None:
            now = now.replace(tzinfo=None)
        
        hours_old = (now - created_at).total_seconds() / 3600
        
        if hours_old <= 0:
            return 1.0
        
        # Exponential decay: score = e^(-hours_old / decay_constant)
        decay_constant = self.time_decay_hours / 2  # Half-life
        return math.exp(-hours_old / decay_constant)
    
    def _calculate_engagement_score(self, tweet: TweetData) -> float:
        """Calculate normalized engagement score for a tweet."""
        total_engagement = (
            tweet.like_count * self.engagement_weights['like_count'] +
            tweet.retweet_count * self.engagement_weights['retweet_count'] +
            tweet.reply_count * self.engagement_weights['reply_count']
        )
        
        if total_engagement < self.min_engagement_threshold:
            return 0.0
        
        # Apply logarithmic scaling to prevent viral tweets from dominating
        engagement_score = math.log10(total_engagement + 1) / 10.0
        
        # Apply time decay
        time_factor = self._calculate_time_decay_factor(tweet.created_at)
        
        return min(engagement_score * time_factor, 1.0)
    
    def analyze_tweets(
        self, 
        tweets: List[TweetData],
        correlation_id: Optional[str] = None
    ) -> List[TweetData]:
        """
        Analyze tweets for telecom keywords and update engagement scores.
        
        Returns enriched tweet data with telecom analysis.
        """
        logger.info("Analyzing tweets for telecom keywords", tweet_count=len(tweets), correlation_id=correlation_id)
        
        analyzed_tweets = []
        
        for tweet in tweets:
            # Detect telecom keywords
            detected_keywords, is_primary, is_secondary = self._detect_telecom_keywords(tweet.text)
            
            # Update tweet with telecom analysis
            tweet.telecom_keywords = detected_keywords
            tweet.is_telecom_related = bool(detected_keywords)
            
            # Recalculate engagement score with potential telecom boost
            base_score = self._calculate_engagement_score(tweet)
            
            if is_primary:
                # Primary telecom keywords get full boost
                tweet.engagement_score = min(base_score * self.boost_multiplier, 1.0)
            elif is_secondary:
                # Secondary telecom keywords get partial boost
                partial_boost = 1.0 + (self.boost_multiplier - 1.0) * 0.5
                tweet.engagement_score = min(base_score * partial_boost, 1.0)
            else:
                tweet.engagement_score = base_score
            
            analyzed_tweets.append(tweet)
        
        logger.info(
            "Tweet analysis completed",
            total_tweets=len(analyzed_tweets),
            telecom_related=sum(1 for t in analyzed_tweets if t.is_telecom_related),
            correlation_id=correlation_id
        )
        
        return analyzed_tweets
    
    def extract_trending_topics(
        self, 
        tweets: List[TweetData],
        max_topics: int = 10,
        correlation_id: Optional[str] = None
    ) -> List[TrendingTopic]:
        """
        Extract trending topics from analyzed tweets.
        
        Args:
            tweets: List of analyzed tweets
            max_topics: Maximum number of trending topics to return
            correlation_id: Request correlation ID
        
        Returns:
            List of trending topics sorted by score
        """
        logger.info("Extracting trending topics", tweet_count=len(tweets), correlation_id=correlation_id)
        
        if len(tweets) < self.min_tweets_for_trending:
            logger.warning("Insufficient tweets for trend analysis", tweet_count=len(tweets))
            return []
        
        # Collect hashtags and their associated tweets
        hashtag_tweets = defaultdict(list)
        hashtag_scores = defaultdict(float)
        hashtag_keywords = defaultdict(set)
        
        for tweet in tweets:
            hashtags = self._extract_hashtags(tweet.text)
            
            for hashtag in hashtags:
                hashtag_tweets[hashtag].append(tweet)
                hashtag_scores[hashtag] += tweet.engagement_score
                
                # Collect related keywords
                if tweet.telecom_keywords:
                    hashtag_keywords[hashtag].update(tweet.telecom_keywords)
        
        # Also consider keyword-based topics (without #)
        keyword_tweets = defaultdict(list)
        keyword_scores = defaultdict(float)
        
        for tweet in tweets:
            for keyword in tweet.telecom_keywords:
                # Only consider significant telecom keywords as topics
                if keyword in self.primary_telecom_keywords:
                    topic_key = keyword.replace(' ', '_')
                    keyword_tweets[topic_key].append(tweet)
                    keyword_scores[topic_key] += tweet.engagement_score
        
        # Generate trending topics
        trending_topics = []
        
        # Process hashtag-based topics
        for hashtag, tweet_list in hashtag_tweets.items():
            if len(tweet_list) < self.min_tweets_for_trending:
                continue
            
            avg_score = hashtag_scores[hashtag] / len(tweet_list)
            is_telecom = any(tweet.is_telecom_related for tweet in tweet_list)
            
            # Apply telecom boost to topic score if applicable
            topic_score = avg_score * self.boost_multiplier if is_telecom else avg_score
            topic_score = min(topic_score, 1.0)
            
            trending_topic = TrendingTopic(
                topic=f"#{hashtag}",
                score=topic_score,
                tweet_count=len(tweet_list),
                related_keywords=list(hashtag_keywords[hashtag])[:10],  # Limit to top 10
                is_telecom_related=is_telecom,
                telecom_boost_applied=is_telecom
            )
            
            trending_topics.append(trending_topic)
        
        # Process keyword-based topics
        for keyword, tweet_list in keyword_tweets.items():
            if len(tweet_list) < self.min_tweets_for_trending:
                continue
            
            avg_score = keyword_scores[keyword] / len(tweet_list)
            
            # Keyword-based topics from telecom keywords always get boost
            topic_score = min(avg_score * self.boost_multiplier, 1.0)
            
            trending_topic = TrendingTopic(
                topic=keyword.replace('_', ' ').title(),
                score=topic_score,
                tweet_count=len(tweet_list),
                related_keywords=[kw for tweet in tweet_list for kw in tweet.telecom_keywords][:10],
                is_telecom_related=True,
                telecom_boost_applied=True
            )
            
            trending_topics.append(trending_topic)
        
        # Sort by score and return top topics
        trending_topics.sort(key=lambda x: x.score, reverse=True)
        result = trending_topics[:max_topics]
        
        logger.info(
            "Trending topics extracted",
            total_topics=len(trending_topics),
            returned_topics=len(result),
            telecom_topics=sum(1 for t in result if t.is_telecom_related),
            correlation_id=correlation_id
        )
        
        return result
    
    def filter_telecom_topics(
        self, 
        topics: List[TrendingTopic],
        min_telecom_score: float = 0.1
    ) -> List[TrendingTopic]:
        """
        Filter topics to only include telecom-related ones.
        
        Args:
            topics: List of trending topics
            min_telecom_score: Minimum score threshold for telecom topics
        
        Returns:
            Filtered list of telecom-related topics
        """
        telecom_topics = [
            topic for topic in topics 
            if topic.is_telecom_related and topic.score >= min_telecom_score
        ]
        
        return sorted(telecom_topics, key=lambda x: x.score, reverse=True)
    
    def analyze_topic_sentiment(self, tweets: List[TweetData]) -> Dict[str, float]:
        """
        Basic sentiment analysis for topics (placeholder for advanced NLP).
        
        This is a simplified implementation. In production, you might want to
        integrate with more sophisticated sentiment analysis services.
        """
        positive_words = {'good', 'great', 'excellent', 'amazing', 'love', 'best', 'awesome', 'fantastic'}
        negative_words = {'bad', 'terrible', 'awful', 'hate', 'worst', 'disappointing', 'problems'}
        
        sentiment_scores = []
        
        for tweet in tweets:
            text_words = set(self._normalize_text(tweet.text).split())
            
            positive_count = len(text_words & positive_words)
            negative_count = len(text_words & negative_words)
            
            if positive_count + negative_count == 0:
                sentiment = 0.0  # Neutral
            else:
                sentiment = (positive_count - negative_count) / (positive_count + negative_count)
            
            sentiment_scores.append(sentiment)
        
        if not sentiment_scores:
            return {"overall": 0.0, "positive_ratio": 0.0, "negative_ratio": 0.0}
        
        overall_sentiment = sum(sentiment_scores) / len(sentiment_scores)
        positive_ratio = sum(1 for s in sentiment_scores if s > 0) / len(sentiment_scores)
        negative_ratio = sum(1 for s in sentiment_scores if s < 0) / len(sentiment_scores)
        
        return {
            "overall": overall_sentiment,
            "positive_ratio": positive_ratio,
            "negative_ratio": negative_ratio
        }
    
    def get_topic_statistics(self, tweets: List[TweetData]) -> Dict[str, Any]:
        """Get comprehensive statistics about the analyzed tweets."""
        total_tweets = len(tweets)
        if total_tweets == 0:
            return {}
        
        telecom_tweets = [t for t in tweets if t.is_telecom_related]
        telecom_count = len(telecom_tweets)
        
        # Engagement statistics
        avg_engagement = sum(t.engagement_score for t in tweets) / total_tweets
        max_engagement = max((t.engagement_score for t in tweets), default=0.0)
        
        # Time distribution
        now = datetime.utcnow()
        recent_tweets = [t for t in tweets if (now - t.created_at).total_seconds() < 3600]  # Last hour
        
        # Keyword frequency
        all_keywords = [kw for t in tweets for kw in t.telecom_keywords]
        keyword_frequency = dict(Counter(all_keywords).most_common(10))
        
        return {
            "total_tweets": total_tweets,
            "telecom_tweets": telecom_count,
            "telecom_percentage": (telecom_count / total_tweets) * 100,
            "average_engagement_score": avg_engagement,
            "max_engagement_score": max_engagement,
            "recent_tweets_count": len(recent_tweets),
            "top_telecom_keywords": keyword_frequency,
            "sentiment_analysis": self.analyze_topic_sentiment(tweets)
        }


# Global trend analyzer instance
trend_analyzer = TrendAnalyzer()
