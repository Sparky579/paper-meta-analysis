from scripts.retrieval.vis_retriever import VisRetriever

def main():
    retriever = VisRetriever()
    
    # 1. Search for Purposes: Outliers, Patterns, Trends
    print("--- Search: Purposes (Outliers, Patterns, Trends) ---")
    queries_purposes = [
        "dimensionality reduction outlier detection",
        "dimensionality reduction pattern recognition",
        "dimensionality reduction trend analysis"
    ]
    for q in queries_purposes:
        print(f"\nQuery: {q}")
        results = retriever.search(
            query=q,
            n_results=3,
            filter_type="description_tasks" # Tasks describe 'what' the user is doing
        )
        for paper in results:
            print(f"Title: {paper['title']}")
            print(f"Content: {paper['content'][:300]}...")

    # 2. Search for Enhancements: Glyphs, Distortion, XAI
    print("\n--- Search: Enhancements (Glyphs, Distortion, XAI) ---")
    queries_enhancements = [
        "dimensionality reduction glyphs",
        "dimensionality reduction distortion visualization",
        "dimensionality reduction explainability"
    ]
    for q in queries_enhancements:
        print(f"\nQuery: {q}")
        results = retriever.search(
            query=q,
            n_results=3,
            filter_type="description_solution" # Solution describes the 'how'
        )
        for paper in results:
            print(f"Title: {paper['title']}")
            print(f"Content: {paper['content'][:300]}...")

if __name__ == "__main__":
    main()
