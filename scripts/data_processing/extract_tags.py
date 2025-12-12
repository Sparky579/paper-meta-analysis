import json
from collections import defaultdict

def extract_tags(input_file, output_file):
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            papers = json.load(f)
    except FileNotFoundError:
        print(f"Error: File not found: {input_file}")
        return
    except json.JSONDecodeError:
        print(f"Error: Invalid JSON in file: {input_file}")
        return

    all_tags = defaultdict(set)
    
    # Counter for statistics
    paper_count = 0
    papers_with_tags_count = 0

    for paper in papers:
        paper_count += 1
        if 'tags' in paper and isinstance(paper['tags'], dict):
            papers_with_tags_count += 1
            for category, tags in paper['tags'].items():
                if isinstance(tags, list):
                    for tag in tags:
                        if isinstance(tag, str):
                            all_tags[category].add(tag)
    
    # Convert sets to sorted lists for JSON serialization
    sorted_tags = {}
    print(f"Processed {paper_count} papers.")
    print(f"Found tags in {papers_with_tags_count} papers.")
    print("\nTag Categories and Counts:")
    
    total_unique_tags = 0
    for category, tags_set in all_tags.items():
        sorted_list = sorted(list(tags_set))
        sorted_tags[category] = sorted_list
        count = len(sorted_list)
        total_unique_tags += count
        print(f"  - {category}: {count} unique tags")

    print(f"\nTotal unique tags across all categories: {total_unique_tags}")

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(sorted_tags, f, indent=4, ensure_ascii=False)
    
    print(f"\nSuccessfully saved aggregated tags to {output_file}")

if __name__ == "__main__":
    input_filename = "data/tagged_papers.json"
    output_filename = "data/all_tags.json"
    extract_tags(input_filename, output_filename)
