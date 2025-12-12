from scripts.retrieval.vis_retriever import VisRetriever
import json

def main():
    retriever = VisRetriever()
    
    # Targeted queries for Solutions to the identified Defects
    defects = {
        "Cluttering_Overlap": [
            "reducing scatterplot clutter",
            "overlap removal in dimensionality reduction",
            "density-based visualization",
            "sampling for scatterplots"
        ],
        "Topology_Loss": [
            "topology preservation metrics",
            "structure preserving projection",
            "denoising autoencoders for visualization",
            "trustworthiness and continuity in projection"
        ],
        "Interpretability_BlackBox": [
            "explanatory dimensionality reduction",
            "interactive t-SNE",
            "parametric projection methods",
            "visualizing projection errors"
        ]
    }
    
    print("=== Iteration 3: Solutions & Deep Dive ===\n")
    
    for defect_name, queries in defects.items():
        print(f"\n>>> Finding Solutions for: {defect_name} <<<\n")
        
        findings = []
        
        for q in queries:
            # Search 'description_solution' to find the 'Fix'
            # Expand 'description_evaluation' to see the 'Evidence'
            results = retriever.search_and_expand(
                query=q,
                search_field="description_solution",
                expand_fields=["description_evaluation", "description_rationale"],
                n_results=3
            )
            
            for res in results:
                if not any(f['title'] == res['title'] for f in findings):
                    findings.append(res)
        
        # Output results for this defect
        for i, paper in enumerate(findings):
            print(f"--- Solution for {defect_name} - Paper {i+1} ---")
            print(f"Title: {paper['title']}")
            print(f"Solution: {paper['primary_match']['content'][:200]}...")
            
            eval_content = paper['context'].get('description_evaluation')
            if eval_content:
                print(f"Evidence (Evaluation): {eval_content[:200]}...")
            else:
                print("Evidence (Evaluation): N/A")
                
            rationale = paper['context'].get('description_rationale')
            if rationale:
                print(f"Rationale: {rationale[:200]}...")
            else:
                print("Rationale: N/A")
            print("")

if __name__ == "__main__":
    main()
