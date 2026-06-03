import html
from enum import Enum
from typing import List, Literal, Optional 
from urllib import response
from pydantic import BaseModel, Field, field_serializer
from google import genai
from google.genai import types

from devsignals.database.schemas import SignalsSchemas
from devsignals.database.database import Database
from devsignals.config import Config

from pathlib import Path

from datetime import datetime, timezone
from google.genai.types import HttpOptions

import time

import asyncio

'''
Dealing with context density and attention drift.

The purpose of this code to extract the most relevant and high-confidence entities and topics for a given Reddit post.

- Entities are concrete, identifiable "things" (products, companies, people) that can be named explicitly or inferred with some confidence.
- Topics are broader, more abstract themes or concepts that may not be explicitly named but are central to the discussion.


'''

BASE_PATH = Path(__file__).parent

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

class BatchResponse(BaseModel):
    results: List[PostAnalysis]

def gen_embeddigs(all_topics):
    client = genai.Client(
            project="google.com:socialmediumgcpdocanalysis",
            location="global",
            vertexai=True
        )
  
    # 2. Get unique list
    unique_topics = list(set(all_topics)) # ["Agent Engine broken", "429 error", "timeout"]

    # 3. Get embeddings for the unique list only
    embeddings_result = client.models.embed_content(
        model="text-embedding-004",
        contents=unique_topics,
        config=types.EmbedContentConfig(task_type="CLUSTERING")
    )

    rows_to_insert = [
        {
            "topic_name": topic_text,
            "embedding": embedding_obj.values,
            "model": "text-embedding-004", # This is the list of 768 floats       # Or a timestamp string if needed
            "row_created_at": datetime.now(timezone.utc).isoformat()          # Or a timestamp string if needed
        }
        for topic_text, embedding_obj in zip(unique_topics, embeddings_result.embeddings)
    ]

    db = Database()
    db.ingest_rows(rows=rows_to_insert, table_name=SignalsSchemas.TopicEmbeddings.TABLE_NAME)

    # 4. Build the Lookup Table
    topic_vector_map = {
        text: embedding.values 
        for text, embedding in zip(unique_topics, embeddings_result.embeddings)
    }
    print(topic_vector_map)    





async def process(posts: list[dict]):

    client = genai.Client(
        vertexai=True, 
        project='google.com:socialmediumgcpdocanalysis', 
        location='global',
        http_options=HttpOptions(
            api_version="v1",
            headers={
                "X-Vertex-AI-LLM-Request-Type": "shared",
                "X-Vertex-AI-LLM-Shared-Request-Type": "priority"
            },
        )
    )

    posts_input = ""    
    for post in posts:
        # Escape fields to prevent malformed XML if the text contains < or >
        safe_title = html.escape(post.get("post_title", ""))
        safe_text = html.escape(post.get("post_text", ""))
        comments = post.get("comments") or ""
        comments_block = f"<comments>{html.escape(comments)}</comments>" if comments else "<comments>No comments available for this post.</comments>"
        subreddit = html.escape(post.get("subreddit_name", ""))

        posts_input += f"""
        <post id="{post['id']}" subreddit="{subreddit}">
            <title>{safe_title}</title>
            <body>{safe_text}</body>
            <comments>
            {comments_block}
            </comments>
        </post>
        """

    # read the markdown template for the prompt
    file_path = BASE_PATH / "signal.md"
    with open(file_path, 'r', encoding='utf-8') as f:
            markdown_string = f.read()

    # munge full prompt together
    prompt = markdown_string + f'''
    {posts_input}
    '''

    # set model config
    config = types.GenerateContentConfig(
        temperature=0.0,
        thinking_config=types.ThinkingConfig(include_thoughts=True, thinking_level="MEDIUM"),
        response_mime_type="application/json",
        response_schema=BatchResponse,
    )

    # call measure and measure call time
    start_time = time.time()
    response = None
    try:
        response = await asyncio.wait_for(
                client.models.generate_content(
                model="gemini-3-flash-preview",
                contents=prompt,
                config=config
            )
        )
        end_time = time.time()
        elapsed_time = end_time - start_time
    except asyncio.exceptions.TimeoutError:
        print("The request timed out. Please try again later.")
        return



    topics = []
    if response.parsed:
        print("\n" + "="*90)
        print(f"{'BATCH AUDIT REPORT (ENTITIES & TOPICS)':^90}")
        print("="*90)

        for i, post_result in enumerate(response.parsed.results, 1):
            print(f"POST #{i}")
            print(f"ID: {post_result.post_id}")
            print(f"Overall Sentiment: {post_result.overall_sentiment.value}")
            print(f"Summary: {post_result.summary}")
            print("-" * 45)
            

            print(f"  [ PRODUCT MENTIONS ]")
            print(f"  {'#':<3} {'Product Name':<25} {'Mention Count':<15} {'Exact Match':<12}")
            for j, t in enumerate(post_result.product_mentions, 1):
                print(f"  {j:<3} {t.name:.<25} {t.mention_count:<15} {t.exact_match:<12}")
      
            # --- Print Dynamic Topics ---
            print(f"  [ TOPICS ]")
            print(f"  {'#':<3} {'Topic Name':<25} {'Rel %':<8} {'Conf %':<8} {'Sentiment'}")
            for j, t in enumerate(post_result.topics, 1):
                print(f"  {j:<3} {t.name:.<25} {t.relevance_score*100:>3.0f}%    {t.confidence_score*100:>3.0f}%    {t.sentiment.value}  {t.sources}")
                topics.append(t.name)  # Collect topics for embedding generation

            # --- Print Concrete Entities ---
            print(f"\n  [ ENTITIES ]")
            print(f"  {'#':<3} {'Entity Name':<25} {'Rel %':<8} {'Conf %':<8} {'Sentiment'}")
            for j, e in enumerate(post_result.entities, 1):
                star = "★" if e.relevance_score >= 0.8 else " "
                print(f"  {j:<3} {star}{e.name:.<24} {e.relevance_score*100:>3.0f}%    {e.confidence_score*100:>3.0f}%    {e.sentiment.value}   {e.sources}")

            print(f"\n  [ FRICTIONS ]")
            print(f"  {'#':<3} {'Category':<25} {'Sev':<6} {'Conf %':<8} {'Evidence Substantiation'}")

            for j, f in enumerate(post_result.frictions, 1):
                # Highlight P1 (Critical) frictions with a star
                star = "★" if f.magnitude.value == "P1" else " "
                
                # Format the row to match your ENTITIES style
                print(f"  {j:<3} {star}{f.name:.<24} {f.magnitude.value:<6} {f.confidence_score*100:>3.0f}%     \"{f.evidence_substantiation}\"")
            
            print("\n  [ POSITIVES ]")
            print(f"  {'#':<3} {'Category':<25} {'Magnitude':<10} {'Conf %':<8} {'Evidence Substantiation'}")       
            for j, p in enumerate(post_result.positives, 1):
                star = "★" if p.magnitude.value == "High" else " "
                print(f"  {j:<3} {star}{p.name:.<24} {p.magnitude.value:<10} {p.confidence_score*100:>3.0f}%     \"{p.evidence_substantiation}\"")  

            print("\n" + "." * 90)

    usage = response.usage_metadata
    print(f"Input Tokens: {usage.prompt_token_count}")
    print(f"[Usage] Output Tokens: {usage.candidates_token_count}")
    print(f"\n[Usage] Total Tokens: {usage.total_token_count}")

    #gen_embeddigs(topics)


    batch_created_at = datetime.now(timezone.utc).isoformat()
    rows = []
    for post in response.parsed.results:
        row = post.model_dump(mode="json")

        if row.get("sources"):
            row["sources"] = ",".join(row["sources"])
        
        row["row_created_at"] = batch_created_at

        rows.append(row)

    db.ingest_rows(rows=rows, table_name=SignalsSchemas.Analysis.TABLE_NAME)


config = Config(config_path="config_prod.yaml")

sql = r'''
SELECT
  submission_id as id,
  submission_created_utc,
  subreddit_name,
  title as post_title,
  selftext as post_text,
  STRING_AGG(comment_body, '\n---\n') AS comments,
FROM
  `google.com:socialmediumgcpdocanalysis.devsignals.reddit_wide` 
WHERE
   subreddit_name = 'Bard'
GROUP BY
 1,2,3,4,5
ORDER BY submission_created_utc DESC
'''
 # subreddit_name = 'Bard'
 # submission_id IN('1k2wgrt', '1r8qc9h', '1rjk0bz', '1rnfvyw', '1rhcqbh', '1reqtvi', '1o6abh9')

db = Database()

#db.create_table(SignalsSchemas.Analysis, drop_if_exists=True)
#db.create_table(SignalsSchemas.TopicEmbeddings, drop_if_exists=True)

df = db.execute_sql(sql, target="posts") 

BATCH_SIZE = 10

# Iterate through the DataFrame in steps of BATCH_SIZE
for i in range(0, len(df), BATCH_SIZE):
    # Slice the dataframe and convert to dicts
    batch_df = df.iloc[i : i + BATCH_SIZE]
    posts_batch = batch_df.to_dict(orient='records')
    
    print(f"Processing batch {i//BATCH_SIZE + 1}... (Rows {i} to {i + len(batch_df)})")
    
    try:
        # Call your existing process function
        process(posts_batch)
        
        # Optional: Small sleep to avoid hitting Rate Limits (RPM) 
        # depending on your Tier
        # time.sleep(1) 
        
    except Exception as e:
        print(f"Error in batch starting at row {i}: {e}")
        # Consider logging the failed IDs to a file here so you can retry them
        continue


#posts = df.head(10).to_dict(orient='records')
#process(posts)