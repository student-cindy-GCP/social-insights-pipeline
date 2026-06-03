import html
from enum import Enum
from typing import Type, TypeVar, Generic, Optional
from urllib import response
from pydantic import BaseModel, Field, field_serializer
from google import genai
from google.genai import types
from xdk import posts

from dataclasses import dataclass

from devsignals.database.schemas import SignalsSchemas
from devsignals.database.database import Database
from devsignals.config import Config

from pathlib import Path

from datetime import datetime, timezone
from google.genai.types import HttpOptions

import time

import asyncio
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)

from devsignals.signal.signal_types import BatchResponse

import structlog
logger = structlog.get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

'''
Dealing with context density and attention drift.

The purpose of this code to extract the most relevant and high-confidence entities and topics for a given Reddit post.

- Entities are concrete, identifiable "things" (products, companies, people) that can be named explicitly or inferred with some confidence.
- Topics are broader, more abstract themes or concepts that may not be explicitly named but are central to the discussion.


'''

BASE_PATH = Path(__file__).parent
config = Config(config_path="config_prod.yaml")

BATCH_SIZE = 10
MAX_CONCURRENT_CALLS = 5

CLIENT = genai.Client(
            vertexai=True, 
            project='google.com:socialmediumgcpdocanalysis', 
            location='global',
            http_options=HttpOptions(
                api_version="v1",
                timeout=180_000, 
                headers={
                    "X-Vertex-AI-LLM-Request-Type": "shared",
                    "X-Vertex-AI-LLM-Shared-Request-Type": "priority"
                },
            )
        )




def print_post_analysis(respsonse):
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

@dataclass
class GenerationMetadata:
    input_tokens: int
    output_tokens: int
    thought_tokens: int
    total_tokens: int
    elapsed_time: float

@dataclass
class GenerationResult(Generic[T]):
    data: T
    metadata: GenerationMetadata
    raw_thoughts: Optional[str] = None

async def process_with_limit(semaphore, posts_batch, batch_info, output_model: Type[T]):
    async with semaphore:
        logger.info(
            "starting_batch",
            batch_info=batch_info 
        )
        try:
            prompt = await format_prompt(posts_batch)
            result = await generate_content(prompt, output_model=output_model)
            await write_to_warehouse(result.data)
            logger.info(
                "finished_batch",
                batch_info=batch_info,
                input_tokens=result.metadata.input_tokens,
                output_tokens=result.metadata.output_tokens,
                thought_tokens=result.metadata.thought_tokens,
                total_tokens=result.metadata.total_tokens,
                elapsed_time=result.metadata.elapsed_time
            )
            return result
        except Exception as e:
            logger.error(
                "error_in_batch",
                batch_info=batch_info,
                error=str(e)
            )


async def format_prompt(posts: list[dict]):
    # read the markdown template for the prompt
    file_path = BASE_PATH / "signal.md"
    with open(file_path, 'r', encoding='utf-8') as f:
            markdown_string = f.read()
    
    # convert posts to XML format for input into the model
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

    prompt = markdown_string + f'''
    {posts_input}
    '''

    return prompt

async def write_to_warehouse(results):
   # create batch for ingestion
    db = Database()
    batch_created_at = datetime.now(timezone.utc).isoformat()
    rows = []
    for post in results.results:
        row = post.model_dump(mode="json")
        row["row_created_at"] = batch_created_at
        if row.get("sources"):
            row["sources"] = ",".join(row["sources"])
        rows.append(row)
    db.ingest_rows(rows=rows, table_name=SignalsSchemas.Analysis.TABLE_NAME)     

@retry(
    wait=wait_exponential(multiplier=1, min=2, max=60), 
    stop=stop_after_attempt(5),
    retry=retry_if_exception_type((asyncio.TimeoutError, Exception)), 
    before_sleep=before_sleep_log(logger, "info"),
    reraise=True 
)
async def generate_content_with_retry(prompt: str, output_model: Type[T]):
    # set model config
    config = types.GenerateContentConfig(
        temperature=0.0,
        thinking_config=types.ThinkingConfig(
            include_thoughts=True, 
            thinking_level="MEDIUM"
        ),
        response_mime_type="application/json",
        response_schema=output_model,
    )

    start_time = time.time()
    response = None
    elapsed_time = None

    response = await asyncio.wait_for(
            CLIENT.aio.models.generate_content(
            model="gemini-3-flash-preview",
            contents=prompt,
            config=config,
        )
        ,timeout=180.0
    )
    end_time = time.time()
    elapsed_time = end_time - start_time


    if response.parsed is None:
        logger.error(
            "generation_failed",
            reason="No parsed response returned from model",
            elapsed_time=round(elapsed_time, 3)
        )
        raise ValueError("No parsed response returned from model")

    return response, elapsed_time
 
async def generate_content(prompt: str, output_model: Type[T]):
    """
    Wrapper to handle the metadata extraction after retries succeed.
    """
    try:
        response, elapsed_time = await generate_content_with_retry(prompt, output_model)
        
        parsed_data = response.parsed
        usage = response.usage_metadata
        metadata = GenerationMetadata(
            input_tokens=usage.prompt_token_count,
            output_tokens=usage.candidates_token_count,
            thought_tokens=usage.thoughts_token_count or 0,
            total_tokens=usage.total_token_count,
            elapsed_time=round(elapsed_time, 3)
        )

        thoughts = None
        if response.candidates and hasattr(response.candidates[0], 'thoughts'):
            thoughts = response.candidates[0].thoughts

        return GenerationResult(
            data=parsed_data,
            metadata=metadata,
            raw_thoughts=thoughts
        )
    except Exception as e:
        logger.error("all_retries_failed", error=str(e))
        return None


async def process_all_batches(df):
      
    tasks = []
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_CALLS) 
    for i in range(0, len(df), BATCH_SIZE):
        batch_df = df.iloc[i : i + BATCH_SIZE]
        posts_batch = batch_df.to_dict(orient='records')
        batch_info = f"batch {i//BATCH_SIZE + 1} (Rows {i} to {i + len(batch_df) - 1})"
        
        task = asyncio.create_task(
            process_with_limit(semaphore, posts_batch, batch_info, output_model=BatchResponse)
        )
        tasks.append(task)
        
    logger.info(
        "queued batches",
        total_batches=len(tasks),
        max_concurrent= MAX_CONCURRENT_CALLS
    )
    
    all_results = await asyncio.gather(*tasks)
    logger.info("All batches processed!")

    return all_results


db = Database()
#db.create_table_from_schema(SignalsSchemas.Analysis, drop_if_exists=True)
df = db.get_raw_signals()
asyncio.run(process_all_batches(df))
