from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
)
import config
from azure_clients import get_index_client, get_search_client, get_openai_client
from it_chunking import load_all_chunks

INDEX_NAME = config.AZURE_SEARCH_IT_INDEX_NAME
BATCH_SIZE = 16


def create_index():
    index_client = get_index_client()
    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SimpleField(name="article_id", type=SearchFieldDataType.String, filterable=True),
        SearchableField(name="title", type=SearchFieldDataType.String),
        SimpleField(name="section", type=SearchFieldDataType.String, filterable=True),
        SearchableField(name="content", type=SearchFieldDataType.String),
        SearchField(
            name="embedding",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=1536,
            vector_search_profile_name="vector-profile",
        ),
    ]
    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name="hnsw-config")],
        profiles=[VectorSearchProfile(name="vector-profile", algorithm_configuration_name="hnsw-config")],
    )
    # purana index ho to hatao (sirf practice ke liye)
    if INDEX_NAME in list(index_client.list_index_names()):
        index_client.delete_index(INDEX_NAME)
        print("Purana index delete kiya")
    index_client.create_or_update_index(
        SearchIndex(name=INDEX_NAME, fields=fields, vector_search=vector_search)
    )
    print("Index ban gaya:", INDEX_NAME)


def ingest():
    openai_client = get_openai_client()
    search_client = get_search_client(INDEX_NAME)
    chunks = load_all_chunks()

    total = 0
    for i in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[i:i + BATCH_SIZE]
        response = openai_client.embeddings.create(
            model=config.AZURE_OPENAI_EMBEDDING_DEPLOYMENT,
            input=[c["content"] for c in batch],
        )
        for chunk, item in zip(batch, response.data):
            chunk["embedding"] = item.embedding
        result = search_client.upload_documents(documents=batch)
        total += sum(1 for r in result if r.succeeded)
    print(f"Total uploaded: {total} / {len(chunks)}")


if __name__ == "__main__":
    create_index()
    ingest()