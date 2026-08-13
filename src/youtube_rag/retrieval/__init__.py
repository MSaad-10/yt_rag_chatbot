from langchain_community.vectorstores import FAISS

from ..config import EMBEDDING_MODEL
from langchain_openai import OpenAIEmbeddings


def load_vector_store(index_path: str) -> FAISS:
    return FAISS.load_local(index_path, OpenAIEmbeddings(model=EMBEDDING_MODEL), allow_dangerous_deserialization=True)


__all__ = ["load_vector_store"]
