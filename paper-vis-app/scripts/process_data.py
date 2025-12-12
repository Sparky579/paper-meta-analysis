import json
import os
from collections import defaultdict
import networkx as nx

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "public", "data")
ROOT_DIR = os.path.dirname(BASE_DIR)

TAXONOMY_PATH = os.path.join(ROOT_DIR, "taxonomy.json")
PAPERS_PATH = os.path.join(ROOT_DIR, "tagged_mapped_papers.json")

def load_json(path):
    with open(path, 'r') as f:
        return json.load(f)

def save_json(data, filename):
    path = os.path.join(DATA_DIR, filename)
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
    print(f"Saved {path}")

def process_hierarchy(taxonomy, papers):
    """
    Convert taxonomy into a hierarchical structure (like a file system)
    and count papers for each leaf node.
    """
    # Count tags in papers
    tag_counts = defaultdict(int)
    for paper in papers:
        tags = paper.get('tags', {})
        for category, tag_list in tags.items():
            if isinstance(tag_list, list):
                for tag in tag_list:
                    tag_counts[tag] += 1
    
    def build_node(name, children_dict):
        node = {"name": name}
        if isinstance(children_dict, dict):
            children = []
            for child_name, child_content in children_dict.items():
                children.append(build_node(child_name, child_content))
            node["children"] = children
        elif isinstance(children_dict, list):
            # Leaf nodes (list of strings)
            children = []
            for tag in children_dict:
                children.append({
                    "name": tag,
                    "value": tag_counts.get(tag, 0)
                })
            node["children"] = children
        return node

    hierarchy = build_node("Taxonomy", taxonomy)
    save_json(hierarchy, "hierarchy.json")

def process_temporal(papers):
    """
    Aggregate paper counts by year and top-level categories.
    Also generate detailed temporal data for all leaf tags.
    """
    # Categories to track
    categories = [
        "data_characteristics",
        "visual_paradigms",
        "analytic_tasks",
        "application_domains",
        "target_audience"
    ]
    
    # Structure: {year: {category: count}}
    yearly_data = defaultdict(lambda: defaultdict(int))
    # Structure: {year: {tag: count}}
    detailed_yearly_data = defaultdict(lambda: defaultdict(int))
    
    for paper in papers:
        year = paper['original_paper'].get('publication_year')
        if not year:
            continue
            
        tags = paper.get('tags', {})
        for cat in categories:
            if cat in tags:
                # Count 1 for the category if any tag exists
                yearly_data[year][cat] += len(tags[cat])
                
                # Count individual tags
                if isinstance(tags[cat], list):
                    for tag in tags[cat]:
                        detailed_yearly_data[year][tag] += 1

    # Convert to list for frontend
    output = []
    min_year = min(yearly_data.keys()) if yearly_data else 2000
    max_year = max(yearly_data.keys()) if yearly_data else 2025
    
    for year in range(min_year, max_year + 1):
        entry = {"year": year}
        for cat in categories:
            entry[cat] = yearly_data[year][cat]
        output.append(entry)
        
    output.sort(key=lambda x: x['year'])
    save_json(output, "temporal.json")
    
    # Detailed output
    detailed_output = []
    all_tags = set()
    for year_data in detailed_yearly_data.values():
        all_tags.update(year_data.keys())
        
    for year in range(min_year, max_year + 1):
        entry = {"year": year}
        for tag in all_tags:
            entry[tag] = detailed_yearly_data[year].get(tag, 0)
        detailed_output.append(entry)
        
    detailed_output.sort(key=lambda x: x['year'])
    save_json(detailed_output, "temporal_detailed.json")

def process_network(papers):
    """
    Build a co-occurrence network of tags with normalized metrics.
    Uses PMI (Pointwise Mutual Information) to measure how much more likely
    two tags co-occur than expected by chance.
    """
    co_occurrence = defaultdict(int)
    tag_counts = defaultdict(int)
    total_papers = len(papers)
    
    for paper in papers:
        tags = []
        paper_tags = paper.get('tags', {})
        for cat_tags in paper_tags.values():
            if isinstance(cat_tags, list):
                tags.extend(cat_tags)
        
        # Unique tags per paper for co-occurrence
        unique_tags = sorted(list(set(tags)))
        
        for tag in unique_tags:
            tag_counts[tag] += 1
            
        for i in range(len(unique_tags)):
            for j in range(i + 1, len(unique_tags)):
                pair = (unique_tags[i], unique_tags[j])
                co_occurrence[pair] += 1
                
    # Create Graph for analysis
    G = nx.Graph()
    
    # Filter nodes: keep top 150 most frequent tags to reduce clutter
    sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)
    top_tags = set([t[0] for t in sorted_tags[:150]])
    
    for tag in top_tags:
        G.add_node(tag, count=tag_counts[tag])
    
    # Calculate normalized metrics
    import math
    
    for (source, target), weight in co_occurrence.items():
        if source in top_tags and target in top_tags:
            # Only keep edges with meaningful co-occurrence (at least 3 papers)
            if weight > 2:
                # Calculate PMI (Pointwise Mutual Information)
                p_source = tag_counts[source] / total_papers
                p_target = tag_counts[target] / total_papers
                p_co = weight / total_papers
                
                # Avoid log(0)
                if p_source > 0 and p_target > 0 and p_co > 0:
                    pmi = math.log2(p_co / (p_source * p_target))
                    
                    # Calculate lift
                    lift = p_co / (p_source * p_target)
                    
                    # Normalized PMI (NPMI) ranges from -1 to 1
                    npmi = pmi / (-math.log2(p_co)) if p_co < 1 else 0
                    
                    # Only add edges with positive PMI (better than random)
                    # and apply a higher threshold to increase variance
                    if pmi > 0.5:  # Increased threshold from 0
                        G.add_edge(source, target, 
                                  weight=weight,
                                  pmi=pmi,
                                  npmi=npmi,
                                  lift=lift)
            
    # Community detection
    try:
        communities = nx.community.greedy_modularity_communities(G)
        community_map = {}
        for i, comm in enumerate(communities):
            for node in comm:
                community_map[node] = i
    except:
        community_map = {}

    nodes = []
    for node in G.nodes():
        nodes.append({
            "id": node, 
            "val": G.nodes[node]['count'],
            "group": community_map.get(node, 0)
        })
            
    links = []
    for u, v, data in G.edges(data=True):
        links.append({
            "source": u, 
            "target": v, 
            "value": data['weight'],
            "pmi": round(data.get('pmi', 0), 2),
            "npmi": round(data.get('npmi', 0), 2),
            "lift": round(data.get('lift', 0), 2)
        })
            
    network = {"nodes": nodes, "links": links}
    save_json(network, "network.json")

def main():
    print("Loading data...")
    taxonomy = load_json(TAXONOMY_PATH)
    papers = load_json(PAPERS_PATH)
    
    print(f"Loaded {len(papers)} papers.")
    
    print("Processing hierarchy...")
    process_hierarchy(taxonomy, papers)
    
    print("Processing temporal data...")
    process_temporal(papers)
    
    print("Processing network data...")
    process_network(papers)
    
    print("Done.")

if __name__ == "__main__":
    main()
