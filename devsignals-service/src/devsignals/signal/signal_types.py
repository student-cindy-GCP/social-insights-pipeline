from enum import Enum
from typing import List, Literal, Optional 
from pydantic import BaseModel, Field, field_serializer



class FrictionMagnitude(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    BLOCKER = "Blocker"

class PositiveMagnitude(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"

class FrictionAnalysis(BaseModel):
    name: str = Field(description="The specific type of friction encountered by the developer.")
    magnitude: FrictionMagnitude
    confidence_score: float = Field(description="0.0-1.0: How certain is the model that this friction exists?")
    evidence_substantiation: str = Field(description="Summarization of the evidence supporting this friction.")

class PositiveAnalysis(BaseModel):
    name: str = Field(description="The specific type of positive sentiment encountered.")
    magnitude: PositiveMagnitude
    confidence_score: float = Field(description="0.0-1.0: How certain is the model that this positive sentiment exists?")
    evidence_substantiation: str = Field(description="Summarization of the evidence supporting this positive sentiment.") 


class ProductMention(BaseModel):
    name: str = Field(description="The text value of the product mentioned.")
    exact_match: bool = Field(description="Whether the product was explicitly named (True) or inferred (False).")
    mention_count: int = Field(
        default=0,
        description="Number of times this product was mentioned across all sources (title, body, comments)."
    )
    sources: List[Literal["title", "body", "comments"]] = Field(
        description="Array of all locations where this product was identified or corroborated."
    )

    @field_serializer('sources')
    def serialize_sources(self, sources: list):
        return ",".join(sources)



class SentimentLevel(str, Enum):
    VERY_NEGATIVE = "Very Negative"
    NEGATIVE = "Negative"
    NEUTRAL = "Neutral"
    POSITIVE = "Positive"
    VERY_POSITIVE = "Very Positive"

class EntityAnalysis(BaseModel):
    name: str = Field(description="The text value of the entity.")
    confidence_score: float = Field(
        ge=0, le=1, 
        description="Certainty that this entity is explicitly present."
    )
    relevance_score: float = Field(
        ge=0, le=1, 
        description="Calculated based on source hierarchy"
    )
    sources: List[Literal["title", "body", "comments"]] = Field(
        description="Array of all locations where this entity was identified or corroborated."
    )
    sentiment: SentimentLevel

    @field_serializer('sources')
    def serialize_sources(self, sources: list):
        return ",".join(sources)

class TopicAnalysis(BaseModel):
    name: str = Field(description="The text value  of the topic")
    confidence_score: float = Field(
        ge=0, le=1, 
        description="Certainty that this topic is explicitly present."
    )
    relevance_score: float = Field(
        ge=0, le=1, 
        description="Calculated based on source hierarchy: Title+Body (0.9+), Body+Comments (0.7), Comments only (<0.4)."
    )
    sources: List[Literal["title", "body", "comments"]] = Field(
        description="Array of all locations where this topic was identified or corroborated."
    )
    sentiment: SentimentLevel

    @field_serializer('sources')
    def serialize_sources(self, sources: list):
        return ",".join(sources)

class NexusAnalysis(BaseModel):
    name: str = Field(description="The text value  of the nexus category")
    evidence_substantiation: str = Field(description="Summarization of the evidence supporting this nexus category.")

class PostAnalysis(BaseModel):
    post_id: str
    summary: str = Field(description="A concise, literal summary of the post's core narrative.")
    overall_sentiment: SentimentLevel
    sentiment_justification: str = Field(description="Briefly explain why this sentiment was chosen.")
    entities: List[EntityAnalysis] = Field(description="List of up to 6 concrete entities in ranked order.")
    topics: List[TopicAnalysis] = Field(description="List of relevant topics in ranked order.")
    frictions: List[FrictionAnalysis] = Field(default_factory=list)
    positives: List[PositiveAnalysis] = Field(default_factory=list)
    product_mentions: List[ProductMention] = Field(default_factory=list)
    nexus_categories: List[NexusAnalysis] = Field(default_factory=list)

class BatchResponse(BaseModel):
    results: List[PostAnalysis]