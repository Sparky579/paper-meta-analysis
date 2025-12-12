import json
import difflib
import re

def load_json(filename):
    with open(filename, 'r', encoding='utf-8') as f:
        return json.load(f)

def flatten_taxonomy(taxonomy):
    """
    Flattens the taxonomy into a dictionary where keys are categories 
    and values are lists of leaf tags.
    """
    flat_taxonomy = {}
    
    for category, subcategories in taxonomy.items():
        flat_taxonomy[category] = []
        for subcategory, groups in subcategories.items():
            for group, tags in groups.items():
                for tag in tags:
                    flat_taxonomy[category].append(tag)
                    
    return flat_taxonomy

def normalize_string(s):
    """
    Simple normalization for string matching.
    """
    return re.sub(r'[^a-zA-Z0-9]', '', s).lower()

def find_best_match(tag, candidates):
    """
    Finds the best match for a tag from a list of candidates.
    """
    # 1. Exact match (case insensitive)
    for candidate in candidates:
        if tag.lower() == candidate.lower():
            return candidate
            
    # 2. Substring match (if one is clearly part of the other)
    # This is risky, so we only do it if the length difference is not too big?
    # Actually, let's skip substring for now and rely on fuzzy matching.
    
    # 3. Fuzzy match
    matches = difflib.get_close_matches(tag, candidates, n=1, cutoff=0.6)
    if matches:
        return matches[0]
        
    return None

def map_tags(all_tags, taxonomy):
    flat_taxonomy = flatten_taxonomy(taxonomy)
    mapping = {}
    
    for category, tags in all_tags.items():
        mapping[category] = {}
        
        # Determine the target category in the new taxonomy
        # The categories in all_tags.json match the keys in taxonomy.json
        if category in flat_taxonomy:
            candidates = flat_taxonomy[category]
        else:
            print(f"Warning: Category '{category}' not found in taxonomy. Skipping.")
            continue
            
        for tag in tags:
            match = find_best_match(tag, candidates)
            if match:
                mapping[category][tag] = match
            else:
                # If no match found, keep the original tag but mark it?
                # Or maybe map to "Other"?
                # For now, let's map it to None so we can see what failed.
                mapping[category][tag] = None
                
    return mapping

def main():
    try:
        all_tags = load_json('data/all_tags.json')
        taxonomy = load_json('data/taxonomy.json')
    except FileNotFoundError as e:
        print(f"Error: {e}")
        return

    mapping = map_tags(all_tags, taxonomy)
    
    # Calculate statistics
    total_tags = 0
    mapped_tags = 0
    
    for category, tags_map in mapping.items():
        for original, mapped in tags_map.items():
            total_tags += 1
            if mapped:
                mapped_tags += 1
                
    print(f"Total tags: {total_tags}")
    print(f"Mapped tags: {mapped_tags}")
    print(f"Coverage: {mapped_tags / total_tags * 100:.2f}%")
    
    with open('data/tag_mapping.json', 'w', encoding='utf-8') as f:
        json.dump(mapping, f, indent=4, ensure_ascii=False)
        
    print("Mapping saved to tag_mapping.json")

if __name__ == "__main__":
    main()
