import json
import os
import requests
import time
import argparse
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configuration
INPUT_FILE = "/home/chengsizhe/codes/vis-paper-analysis/filtered_papers.json"
OUTPUT_DIR = "/home/chengsizhe/codes/vis-paper-analysis/pdfs/"
METADATA_OUTPUT_FILE = "/home/chengsizhe/codes/vis-paper-analysis/downloaded_papers_metadata.json"

def search_arxiv(title):
    """Search arXiv for a paper by title."""
    # Clean title for search query
    clean_title = title.replace(':', ' ').replace('-', ' ')
    query = f'ti:"{clean_title}"'
    params = {
        'search_query': query,
        'start': 0,
        'max_results': 1
    }
    url = 'http://export.arxiv.org/api/query'
    try:
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            root = ET.fromstring(response.content)
            # Namespace for atom
            ns = {'atom': 'http://www.w3.org/2005/Atom'}
            entry = root.find('atom:entry', ns)
            if entry is not None:
                arxiv_title = entry.find('atom:title', ns).text.strip().replace('\n', ' ')
                # Simple check if titles match reasonably well (ignoring case and some punctuation)
                # This is a heuristic.
                if title.lower().split()[:3] == arxiv_title.lower().split()[:3]: # Check first 3 words match
                    id_url = entry.find('atom:id', ns).text
                    pdf_link = entry.find("atom:link[@title='pdf']", ns)
                    if pdf_link is not None:
                        return pdf_link.attrib['href']
                    # Fallback: construct PDF link from ID
                    # ID format: http://arxiv.org/abs/2101.12345v1
                    arxiv_id = id_url.split('/abs/')[-1]
                    return f"http://arxiv.org/pdf/{arxiv_id}.pdf"
    except Exception as e:
        print(f"Error searching arXiv for '{title}': {e}")
    return None

def download_pdf(url, save_path):
    """Download PDF from a URL."""
    try:
        response = requests.get(url, stream=True, timeout=30)
        if response.status_code == 200:
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        else:
            print(f"Failed to download {url}: Status {response.status_code}")
    except Exception as e:
        print(f"Exception downloading {url}: {e}")
    return False

def process_paper_download(paper):
    analysis = paper.get('analysis', {})
    if analysis.get('decision') != 'KEEP':
        return None

    original_paper = paper.get('original_paper', {})
    title = original_paper.get('title', 'No Title')
    
    # Create filename safe string
    safe_title = "".join([c for c in title if c.isalpha() or c.isdigit() or c==' ']).rstrip()
    filename = f"{safe_title.replace(' ', '_')}.pdf"
    save_path = os.path.join(OUTPUT_DIR, filename)
    
    if os.path.exists(save_path):
        # Already downloaded
        paper['local_pdf_path'] = save_path
        return paper

    print(f"Searching for: {title}")
    pdf_url = search_arxiv(title)
    
    if pdf_url:
        print(f"Found arXiv URL for '{title}': {pdf_url}")
        if download_pdf(pdf_url, save_path):
            print(f"Downloaded: {filename}")
            paper['local_pdf_path'] = save_path
            paper['pdf_url'] = pdf_url
            return paper
    else:
        print(f"Not found on arXiv: {title}")
    
    return None # Or return paper without pdf path if we want to keep track of failures

def main():
    parser = argparse.ArgumentParser(description="Batch download PDFs")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of papers")
    parser.add_argument("--threads", type=int, default=4, help="Number of threads (keep low for arXiv)")
    args = parser.parse_args()

    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    print(f"Loading papers from {INPUT_FILE}...")
    try:
        with open(INPUT_FILE, 'r') as f:
            papers = json.load(f)
    except FileNotFoundError:
        print(f"Error: Input file {INPUT_FILE} not found.")
        return

    keep_papers = [p for p in papers if p.get('analysis', {}).get('decision') == 'KEEP']
    print(f"Found {len(keep_papers)} papers to process.")

    if args.limit:
        keep_papers = keep_papers[:args.limit]

    downloaded_papers = []
    
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = [executor.submit(process_paper_download, paper) for paper in keep_papers]
        
        for future in as_completed(futures):
            result = future.result()
            if result:
                downloaded_papers.append(result)
                
    print(f"Downloaded {len(downloaded_papers)} PDFs.")
    with open(METADATA_OUTPUT_FILE, 'w') as f:
        json.dump(downloaded_papers, f, indent=4)

if __name__ == "__main__":
    main()
