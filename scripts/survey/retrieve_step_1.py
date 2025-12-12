from scripts.retrieval.vis_retriever import VisRetriever

def main():
    retriever = VisRetriever()
    
    # 1. Broad search for "2D dimensionality reduction" usage
    print("--- Broad Search: 2D Dimensionality Reduction ---")
    results = retriever.search(
        query="2D dimensionality reduction visualization usage",
        n_results=5,
        filter_type="description_solution" # Focus on solutions first
    )
    
    for paper in results:
        print(f"\nTitle: {paper['title']}")
        print(f"Content: {paper['content'][:500]}...")

    # 2. Search for stages (preprocessing vs layout)
    print("\n--- Search: Stages (Preprocessing vs Layout) ---")
    results_stages = retriever.search(
        query="dimensionality reduction as preprocessing vs layout",
        n_results=5,
        filter_type="description_rationale" # Rationale often explains 'why' and 'when'
    )
    for paper in results_stages:
        print(f"\nTitle: {paper['title']}")
        print(f"Content: {paper['content'][:500]}...")

if __name__ == "__main__":
    main()
