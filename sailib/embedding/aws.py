import numpy as np
from typing import List

import json
import boto3

EMBEDDING_MODEL = "amazon.titan-embed-text-v2:0"

g_bedrock = boto3.client(service_name="bedrock-runtime")

def _embedding_one(text: str) -> List[float]:
    global g_bedrock
    response = g_bedrock.invoke_model(
        modelId=EMBEDDING_MODEL,
        body=json.dumps({"inputText": text}),
        contentType="application/json"
    )
    output = json.loads(response['body'].read())
    return output["embedding"]

def embedding(texts: List[str]) -> np.ndarray:
    """
    Call AWS Titan Embeddings to embed a list of texts.
    """
    _embedings = [_embedding_one(text) for text in texts]
    return _embedings
