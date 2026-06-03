WITH submissions AS(
    SELECT 
    *
    FROM `cloude-sandbox.devsignals.reddit_submissions` 
    QUALIFY 
        ROW_NUMBER() OVER (
            PARTITION BY submission_id
            ORDER BY row_created_at DESC
        ) = 1
)
, comments as(
    SELECT
    *
    , ROW_NUMBER() OVER(
        PARTITION BY submission_id 
        ORDER BY comment_created_utc ASC
        ) as comment_rank
    FROM(
        SELECT 
        *
        FROM `cloude-sandbox.devsignals.reddit_comments` 
        QUALIFY 
            ROW_NUMBER() OVER (
                PARTITION BY comment_id
                ORDER BY row_created_at DESC
            ) = 1
    )
), wide as(
    SELECT 
    s.* 
    , c.comment_id 
    , c.body as comment_body
    , c.comment_rank
    , c.comment_created_utc as comment_created_utc
    , c.row_created_at as comment_row_created_at
    FROM submissions as s
    JOIN comments as c
    ON s.submission_id = c.submission_id
), wide_top as(
    SELECT 
    submission_id
    , ANY_VALUE(submission_created_utc) as submission_created_utc
    , ANY_VALUE(subreddit_name) as subreddit_name
    , ANY_VALUE(author) as subreddit_author
    , ANY_VALUE(shortlink) as shortlink
    , ANY_VALUE(title) as submission_title
    , STRING_AGG(
        CONCAT("*~*~*\n", comment_body), 
        "\n" 
        ORDER BY comment_rank ASC
        ) as comment_corpus
    , MAX(comment_rank) as total_comments
    FROM wide
    WHERE comment_rank <= 50
    GROUP BY submission_id
)

SELECT 
  * EXCEPT (full_response),
  SAFE_CAST(JSON_VALUE(full_response, "$.model_version") AS STRING) as model_version,
  SAFE_CAST(JSON_VALUE(full_response, "$.candidates[0].avg_logprobs") AS FLOAT64) as logprob,
  SAFE_CAST(JSON_VALUE(full_response, "$.usage_metadata.prompt_token_count") AS INT64) as input_tokens,
  SAFE_CAST(JSON_VALUE(full_response, "$.usage_metadata.thoughts_token_count") AS INT64) as thought_tokens,
  SAFE_CAST(JSON_VALUE(full_response, "$.usage_metadata.candidates_token_count") AS INT64) as output_tokens,
  SAFE_CAST(JSON_VALUE(full_response, "$.usage_metadata.total_token_count") AS INT64) as total_tokens,
  FROM(
    SELECT
    submission_id,
    submission_created_utc,
    subreddit_name,
    shortlink,
    subreddit_author,
    AI.GENERATE(
    prompt => CONCAT(
        "\nTitle: ", submission_title, 
        "\nComments: ", comment_corpus,
        "\n\nInstructions:", 
        "\n* Sentiment Score should be an integer from 0 to 100. 100 being this highest",
        "\n* Senitment Reasoning: Briefly explain the logic behind the sentiment score.",
        "\n* Entities should be ranked highest to lowest relative to their importance.",
        "\n* Doc Category: Classify as 'None', 'Implicit', 'Explicit'.",
        "\n-- 'None' means that the title nor comments related to anything specific to documentation.",
        "\n-- 'Explicit' means that the title or comments explicity cited a specific docuemenation e.g, 'Accoding to the Google Cloud Documentaton ORdocumentation realted to an SDK'.",
        "\n-- 'Implicit' means that the title or comments mentions the concept of documentation but did not cite a specific soruce.",
        "\n* Doc Category Reasoning: Briefly explain the logic for assigned category."
        ),
    model_params => JSON '{"generation_config":{"temperature": 0.0}}',
    output_schema => '''
            key_entities ARRAY<STRING>, 
            main_topics ARRAY<STRING>, 
            sentiment_score INT64, 
            summary_one_sentence STRING,
            sentiment_reasoning STRING,
            doc_category STRING,
            doc_category_reasoninig STRING
        '''
        ).*
    FROM wide_top
  )



