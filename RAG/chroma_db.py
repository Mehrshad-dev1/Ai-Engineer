import chromadb

from chromadb.utils.embedding_functions import (
    SentenceTransformerEmbeddingFunction,
)
from expansion_answer import chunks_and_metadata, EMBEDDING_MODEL

if __name__ == "__main__":
    # get chunks and metadata
    chunks, chunk_metadata = chunks_and_metadata()
    # set embidding function for ChromaDB
    chroma_function = SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL)

    # create a ChromaDB client
    chroma_client = chromadb.PersistentClient(path="./data/my_chroma_db")

    # create a collection in ChromaDB
    collection_name = "northstar_annual_report"
    collection = chroma_client.get_or_create_collection(
        name =collection_name,
        embedding_function=chroma_function
    )

    #store data into ChromaDB (if have many chunks, store as a small batch)
    collection.add(
        documents=chunks,
        metadatas=chunk_metadata,
        ids=[f"chunk_{i}" for i in range(len(chunks))]
    )

    print(f"Successfully added {len(chunks)} chunks to the database!")
    print(collection.count())


