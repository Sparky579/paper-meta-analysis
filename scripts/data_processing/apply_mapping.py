import json
import os

def load_json(filename):
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"Error: File {filename} not found.")
        return None

def apply_mapping(papers, mapping):
    normalized_papers = []
    
    stats = {
        'total_tags': 0,
        'mapped_tags': 0,
        'unmapped_tags': 0
    }
    
    for paper in papers:
        new_paper = paper.copy()
        if 'tags' in paper:
            new_tags = {}
            custom_tags = []
            
            for category, tags_list in paper['tags'].items():
                new_tags[category] = []
                if category in mapping:
                    for tag in tags_list:
                        stats['total_tags'] += 1
                        # Check if tag is in mapping
                        if tag in mapping[category]:
                            mapped_tag = mapping[category][tag]
                            if mapped_tag and mapped_tag != "Other":
                                new_tags[category].append(mapped_tag)
                                stats['mapped_tags'] += 1
                            else:
                                # Map to custom_tags if "Other" or None
                                custom_tags.append(tag)
                                stats['unmapped_tags'] += 1
                        else:
                            # No mapping found
                            custom_tags.append(tag)
                            stats['unmapped_tags'] += 1
                            
                # Remove duplicates
                new_tags[category] = sorted(list(set(new_tags[category])))
            
            # Add custom_tags if any
            if custom_tags:
                new_tags['custom_tags'] = sorted(list(set(custom_tags)))
                
            new_paper['tags'] = new_tags
        normalized_papers.append(new_paper)
        
    print(f"Normalization complete.")
    print(f"Total tags processed: {stats['total_tags']}")
    print(f"Mapped tags: {stats['mapped_tags']}")
    print(f"Unmapped/Custom tags: {stats['unmapped_tags']}")
    
    return normalized_papers

def main():
    mapping_file = 'data/tag_mapping_complete.json'
    input_file = 'data/tagged_papers.json'
    output_file = 'data/tagged_mapped_papers.json'
    
    if not os.path.exists(mapping_file):
        # Fallback to the partial mapping if complete one is not ready
        if os.path.exists('data/tag_mapping.json'):
            print(f"Warning: {mapping_file} not found. Using partial mapping tag_mapping.json")
            mapping_file = 'data/tag_mapping.json'
        else:
            print("Error: No mapping file found. Please run generate_tag_mapping.py first.")
            return

    mapping = load_json(mapping_file)
    papers = load_json(input_file)
    
    if mapping and papers:
        normalized_papers = apply_mapping(papers, mapping)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(normalized_papers, f, indent=4, ensure_ascii=False)
            
        print(f"Saved normalized papers to {output_file}")

if __name__ == "__main__":
    main()
