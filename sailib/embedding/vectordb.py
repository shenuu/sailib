import chromadb

from sailib.embedding import tfidf
from sailib.embedding import aws

class VectorDB:
    def __init__(self, collection: str="sailib", embedding=None):
        self.client = chromadb.Client()
        self.embedding = embedding or tfidf.embedding
        self.collection = self.client.get_or_create_collection(name=collection)

    def add(self, ids: list[str], texts: list[str], metadatas: list[dict] = None):
        """Add texts to the vector database."""
        embeddings = self.embedding(texts)
        self.collection.add(ids=ids, embeddings=embeddings, metadatas=metadatas)

    def get(self, query: str, where: None|dict = None, n: int = 5):
        """Query the vector database."""
        embeddings = self.embedding([query])
        return self.collection.query(query_embeddings=embeddings, where=where, n_results=n)

    def delete(self, ids: None|list = None, where: None|dict = None):
        """Delete documents from the vector database."""
        self.collection.delete(ids=ids, where=where)