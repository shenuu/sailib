from typing import List

import numpy as np

from sklearn.feature_extraction.text import TfidfVectorizer
g_vectorizer = TfidfVectorizer()
g_fitted = False

def embedding(texts: List[str]) -> np.ndarray:
    global g_vectorizer, g_fitted
    if not g_fitted:
        g_vectorizer.fit(texts)
        g_fitted = True
    vectors = g_vectorizer.transform(texts)
    return vectors.toarray()