import json
import requests
import time
import os
from tqdm import tqdm

INPUT_FILE = 'data/papers_2015_2025.json'
OUTPUT_FILE = 'data/papers_with_metadata.json'

def fetch_openalex(title):
    url = f"https://api.openalex.org/works?search={title}&per-page=1"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data['results']:
                result = data['results'][0]
                # Check if title match is close enough to avoid false positives?
                # For now, assume top result is correct if it exists.
                return {
                    'source': 'OpenAlex',
                    'doi': result.get('doi'),
                    'title': result.get('title'),
                    'publication_year': result.get('publication_year'),
                    'authors': [{'name': a['author']['display_name'], 'id': a['author']['id']} for a in result.get('authorships', [])],
                    'venue': result.get('primary_location', {}).get('source', {}).get('display_name'),
                    'cited_by_count': result.get('cited_by_count'),
                    'concepts': [c['display_name'] for c in result.get('concepts', [])[:5]],
                    'abstract': reconstruct_abstract(result.get('abstract_inverted_index'))
                }
    except Exception as e:
        print(f"OpenAlex error for {title}: {e}")
    return None

def reconstruct_abstract(inverted_index):
    if not inverted_index:
        return None
    abstract_words = {}
    for word, positions in inverted_index.items():
        for pos in positions:
            abstract_words[pos] = word
    return " ".join([abstract_words[i] for i in sorted(abstract_words.keys())])

def fetch_semantic_scholar(title):
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={title}&limit=1&fields=title,authors,venue,year,externalIds,citationCount,abstract"
    try:
        # Sleep to respect rate limits (1 request per second for public API is safe-ish)
        time.sleep(1.5) 
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data['data']:
                result = data['data'][0]
                return {
                    'source': 'SemanticScholar',
                    'doi': result.get('externalIds', {}).get('DOI'),
                    'title': result.get('title'),
                    'publication_year': result.get('year'),
                    'authors': [{'name': a['name'], 'id': a['authorId']} for a in result.get('authors', [])],
                    'venue': result.get('venue'),
                    'cited_by_count': result.get('citationCount'),
                    'abstract': result.get('abstract')
                }
        elif response.status_code == 429:
            print("Semantic Scholar 429, sleeping longer...")
            time.sleep(5)
    except Exception as e:
        print(f"Semantic Scholar error for {title}: {e}")
    return None

def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Input file {INPUT_FILE} not found.")
        return

    with open(INPUT_FILE, 'r') as f:
        data = json.load(f)

    # The json structure seems to be {"papers-2015-2025": [...]}
    papers = data.get("papers-2015-2025", [])
    
    print(f"Found {len(papers)} papers to process.")
    
    # Check if output file exists to resume? 
    # For simplicity, we'll start fresh or append if we want to be fancy. 
    # Let's just process all and save at the end, but maybe save intermediate results if it's slow.
    
    enriched_papers = []
    
    # For testing, let's limit to first 10 if we want to be quick, but user asked for batch.
    # I'll add a limit for now to verify it works, then remove it or ask user.
    # Actually, let's just process them. There are ~800 lines in view, maybe a few hundred papers?
    # The file size is 2.7MB, so maybe a few thousand papers.
    # 3000 papers * 1 sec = 3000 seconds = 50 mins. That's too long for a single run without feedback.
    # I'll implement a checkpointing mechanism.

    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, 'r') as f:
            try:
                enriched_papers = json.load(f)
                print(f"Loaded {len(enriched_papers)} already processed papers.")
            except:
                print("Output file corrupt or empty, starting fresh.")
                enriched_papers = []

    processed_titles = {p.get('original_title') for p in enriched_papers}

    try:
        for i, paper in enumerate(tqdm(papers)):
            title = paper.get('title')
            if not title or title in processed_titles:
                continue

            metadata = fetch_openalex(title)
            if not metadata:
                metadata = fetch_semantic_scholar(title)
            
            if metadata:
                paper_data = paper.copy()
                paper_data['original_title'] = title # keep original title key for tracking
                paper_data.update(metadata)
                
                # If metadata didn't provide abstract (e.g. OpenAlex failed to have one), 
                # and we have a truncated one in original, we might want to try Semantic Scholar specifically for abstract?
                # But for now, let's assume if we got metadata, we got what we could.
                # Actually, if OpenAlex returns None for abstract, we should try Semantic Scholar.
                
                original_abstract = paper.get('abstract') or ''
                if not paper_data.get('abstract') and original_abstract.endswith('...'):
                     # Try fallback for abstract if we only got partial metadata or OpenAlex had no abstract
                     ss_data = fetch_semantic_scholar(title)
                     if ss_data and ss_data.get('abstract'):
                         paper_data['abstract'] = ss_data['abstract']
                         if paper_data.get('source') == 'OpenAlex':
                             paper_data['abstract_source'] = 'SemanticScholar'

                # Skip papers without abstract
                if not paper_data.get('abstract'):
                    continue

                enriched_papers.append(paper_data)
            else:
                # Skip if no metadata found
                continue

            # Save every 50 papers
            if len(enriched_papers) % 50 == 0:
                with open(OUTPUT_FILE, 'w') as f:
                    json.dump(enriched_papers, f, indent=4)
                
    except KeyboardInterrupt:
        print("Stopping...")
    
    # Final save
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(enriched_papers, f, indent=4)
    print(f"Saved {len(enriched_papers)} papers to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
