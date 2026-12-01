from azure.search.documents.models import VectorizedQuery
import config
from azure_clients import get_search_client
from embeddings import get_embedding

search_client = get_search_client(config.AZURE_SEARCH_IT_INDEX_NAME)


def search_it_kb(query, top=3):
    """IT knowledge base me hybrid search. IT KB sab employees ke liye hai, isliye group filter nahi."""
    vector_query = VectorizedQuery(
        vector=get_embedding(query),
        k_nearest_neighbors=top,
        fields="embedding",
    )
    results = search_client.search(
        search_text=query,
        vector_queries=[vector_query],
        select=["article_id", "title", "section", "content"],
        top=top,
    )
    return [
        {
            "article_id": r["article_id"],
            "title": r["title"],
            "section": r["section"],
            "content": r["content"],
            "score": r["@search.score"],
        }
        for r in results
    ]


if __name__ == "__main__":
    for q in ["My VPN is not working", "How do I reset my password?",
              "Emails are not coming in Outlook", "I lost my phone and cannot approve sign in"]:
        print("\nQ:", q)
        for h in search_it_kb(q):
            print(f"  {round(h['score'], 4)} | {h['article_id']} | {h['section']}")