from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field, field_validator, HttpUrl

class Post(BaseModel):
    platform: Literal['x','youtube','reddit','instagram','facebook','linkedin','other']
    external_id: str = Field(min_length=1,max_length=200)
    text: str = Field(min_length=1,max_length=12000)
    url: HttpUrl
    published_at: datetime
    engagement: int = Field(default=0,ge=0,le=10**10)
    topics: list[str] = Field(default_factory=list,max_length=20)
    @field_validator('published_at')
    @classmethod
    def utc(cls,v):
        if v.tzinfo is None: raise ValueError('timezone required')
        return v.astimezone(timezone.utc)
    @field_validator('topics')
    @classmethod
    def topics_valid(cls,v):
        if any(not t.strip() or len(t)>80 for t in v): raise ValueError('invalid topic')
        return v

class Ingest(BaseModel):
    posts: list[Post] = Field(min_length=1,max_length=100)

class Search(BaseModel):
    question: str = Field(min_length=3,max_length=1000)
    top_k: int = Field(default=12,ge=3,le=30)

class Collect(BaseModel):
    platform: Literal['x','youtube']
    query: str = Field(min_length=2,max_length=300)
    limit: int = Field(default=20,ge=10,le=50)
