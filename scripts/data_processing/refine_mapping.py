import json
import requests
import time
import os
import argparse
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configuration
API_KEY = "AIzaSyCqVg3CbqjJS1CERlnuz0pI36Y1JPEBEtI"
MODEL_NAME = "models/gemini-2.5-pro" 
API_URL = f"https://generativelanguage.googleapis.com/v1beta/{MODEL_NAME}:generateContent?key={API_KEY}"

PROMPT_TEMPLATE = """You are an expert taxonomist in Information Visualization.
Your task is to VERIFY and CORRECT a list of tag mappings.

**Taxonomy for {category}:**
{taxonomy_subset}

**List of Mappings to Verify:**
{mapping_chunk}

**Instructions:**
1. Review each mapping in the list.
2. If a mapping is INCORRECT (semantically wrong, e.g., "Big Data" -> "Video Data"), provide the CORRECT mapping from the taxonomy.
3. If a mapping is CORRECT, you can skip it or return the same mapping.
4. If the original tag is "Other" or null, try to map it to the taxonomy.
5. If the tag cannot be mapped to anything in the taxonomy, map it to "Other".
6. Return a STRICT JSON object containing ONLY the corrected or verified mappings.

**Output Format:**
{{
  "Original Tag 1": "Corrected Mapped Tag A",
  "Original Tag 2": "Corrected Mapped Tag B"
}}
"""

class RateLimiter:
    def __init__(self, max_per_minute):
        self.interval = 60.0 / max_per_minute
        self.last_call = 0
        self.lock = threading.Lock()

    def wait(self):
        with self.lock:
            now = time.time()
            elapsed = now - self.last_call
            if elapsed < self.interval:
                time.sleep(self.interval - elapsed)
            self.last_call = time.time()

def call_gemini(category, taxonomy_subset, mapping_chunk):
    prompt = PROMPT_TEMPLATE.format(
        category=category,
        taxonomy_subset=json.dumps(taxonomy_subset, indent=2),
        mapping_chunk=json.dumps(mapping_chunk, indent=2)
    )
    
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    
    headers = {'Content-Type': 'application/json'}
    
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        if response.status_code == 200:
            result = response.json()
            try:
                text_content = result['candidates'][0]['content']['parts'][0]['text']
                return json.loads(text_content)
            except (KeyError, json.JSONDecodeError, IndexError) as e:
                print(f"Error parsing API response: {e}")
                return None
        else:
            print(f"API Error {response.status_code}: {response.text}")
            return None
    except Exception as e:
        print(f"Exception: {e}")
        return None

def process_chunk(category, taxonomy_subset, chunk, rate_limiter):
    rate_limiter.wait()
    print(f"Refining chunk of {len(chunk)} mappings for {category}...")
    return call_gemini(category, taxonomy_subset, chunk)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threads", type=int, default=10)
    parser.add_argument("--rpm", type=int, default=20)
    args = parser.parse_args()

    # Load data
    try:
        with open('data/tag_mapping_complete.json', 'r') as f:
            mapping = json.load(f)
        with open('data/taxonomy.json', 'r') as f:
            taxonomy = json.load(f)
    except FileNotFoundError as e:
        print(f"Error loading files: {e}")
        return

    rate_limiter = RateLimiter(args.rpm)
    
    tasks = []
    
    # Process all mappings
    for category, tags_map in mapping.items():
        if category not in taxonomy:
            continue
            
        # Convert dict to list of items for chunking
        items = list(tags_map.items())
        print(f"Category '{category}': {len(items)} tags to refine.")
        
        # Chunk size
        chunk_size = 50
        chunks = [dict(items[i:i + chunk_size]) for i in range(0, len(items), chunk_size)]
        
        taxonomy_subset = taxonomy[category]
        
        for chunk in chunks:
            tasks.append((category, taxonomy_subset, chunk))

    print(f"Total tasks: {len(tasks)}")
    
    results = []
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = [executor.submit(process_chunk, t[0], t[1], t[2], rate_limiter) for t in tasks]
        
        for future in as_completed(futures):
            res = future.result()
            if res:
                results.append(res)
                
    # Update mapping with refinements
    updates_count = 0
    for res in results:
        for tag, new_mapped in res.items():
            # Find which category this tag belongs to
            for cat, tags_map in mapping.items():
                if tag in tags_map:
                    if tags_map[tag] != new_mapped:
                        tags_map[tag] = new_mapped
                        updates_count += 1
                    break
                    
    print(f"Refined {updates_count} mappings.")
    
    # Save updated mapping
    with open('data/tag_mapping_complete.json', 'w', encoding='utf-8') as f:
        json.dump(mapping, f, indent=4, ensure_ascii=False)
        
    print("Saved refined mapping to tag_mapping_complete.json")

if __name__ == "__main__":
    main()
