import time
from typing import List, Dict, Any, Optional
from scripts.retrieval.vis_retriever import VisRetriever
from .llm_utils import LLMClient

class BaseAgent:
    def __init__(self, name: str, event_callback=None):
        self.name = name
        self.llm = LLMClient()
        self.event_callback = event_callback

    def set_callback(self, callback):
        self.event_callback = callback

    def log(self, message: str, type: str = "log", data: Any = None):
        if self.event_callback:
            self.event_callback({
                "type": type,
                "agent": self.name,
                "message": message,
                "data": data,
                "timestamp": time.time()
            })
        else:
            print(f"[{self.name}] {message}")

class ChiefArchitect(BaseAgent):
    """
    Role: High-level planner and supervisor.
    """
    def __init__(self, event_callback=None):
        super().__init__(name="Chief Architect", event_callback=event_callback)

    def define_phases(self, user_query: str) -> Dict[str, Any]:
        self.log(f"Defining execution phases for: {user_query}")
        prompt = f"""
        You are the Chief Architect.
        User Query: "{user_query}"
        
        Define a rigorous, multi-phase research plan.
        CRITICAL: You must consider the DATA FORMAT implied by the query (e.g., Graph Data, Tabular Data, Time-Series, Text).
        Ensure at least one phase explicitly addresses data processing or format-specific challenges.

        Standard phases usually are:
        1. "Broad Scan": Identify key themes and scope.
        2. "Specific Investigation": Deep dive into specific methods/directions.
        3. "Synthesis": Compile the final report.
        
        You can customize these phases based on the query complexity.
        
        Output JSON:
        {{
            "phases": [
                {{
                    "name": "Phase Name",
                    "goal": "Specific goal of this phase",
                    "expected_output": "Description of what constitutes success"
                }},
                ...
            ]
        }}
        """
        return self.llm.chat_complete_json("You are a research architect.", prompt)

    def review_phase_output(self, phase: str, output_data: Any) -> Dict[str, Any]:
        """
        Decides if a phase is complete or needs more work.
        """
        prompt = f"""
        You are the Chief Architect.
        Phase: "{phase}"
        Current Output: {str(output_data)[:2000]}...
        
        Is this output sufficient to move to the next phase?
        If NO, provide specific feedback on what is missing.
        
        Output JSON:
        {{
            "approved": boolean,
            "feedback": "Specific instructions if not approved, or empty string"
        }}
        """
        return self.llm.chat_complete_json("You are a strict supervisor.", prompt)

class LiteratureScout(BaseAgent):
    """
    Role: Broad scan of the literature.
    """
    def __init__(self, event_callback=None):
        super().__init__(name="Literature Scout", event_callback=event_callback)
        self.retriever = VisRetriever()

    def scout(self, query: str) -> Dict[str, Any]:
        self.log(f"Searching database for: '{query}'...", type="tool_call", data={"tool": "VisRetriever.search_and_expand", "query": query})
        results = self.retriever.search_and_expand(
            query=query,
            search_field="abstract",
            expand_fields=[],
            n_results=20
        )
        self.log(f"Found {len(results)} papers.", type="tool_result", data={"count": len(results), "titles": [r['title'] for r in results[:5]]})
        
        years = [r['metadata'].get('year', 'Unknown') for r in results]
        titles = [r['title'] for r in results]
        
        summary_prompt = f"""
        Summarize the landscape based on these 20 papers.
        Papers: {titles}
        Years: {years}
        
        Output JSON:
        {{
            "overview": "Brief overview of the landscape",
            "key_themes": ["theme1", "theme2"],
            "suggested_directions": ["dir1", "dir2"]
        }}
        """
        self.log("Generating summary...", type="thinking", data={"prompt": summary_prompt})
        response = self.llm.chat_complete_json("You are a literature scout.", summary_prompt)
        response['_retrieved_papers'] = results
        return response

class MethodSpecialist(BaseAgent):
    """
    Role: Deep dive into a specific direction.
    """
    def __init__(self, event_callback=None):
        super().__init__(name="Method Specialist", event_callback=event_callback)
        self.retriever = VisRetriever()

    def deep_dive(self, direction: str, feedback: Optional[str] = None) -> Dict[str, Any]:
        self.log(f"Diving into direction: {direction}")
        if feedback:
            self.log(f"Addressing Feedback: {feedback}")
            
        # Construct query based on direction and feedback
        query = direction
        if feedback:
            query += f" {feedback}"
            
        # Search
        self.log(f"Retrieving detailed methods for: '{query}'...", type="tool_call", data={"tool": "VisRetriever.search_and_expand", "query": query})
        results = self.retriever.search_and_expand(
            query=query,
            search_field="description_solution",
            expand_fields=["description_data", "description_rationale"],
            n_results=4
        )
        self.log(f"Retrieved {len(results)} relevant papers.", type="tool_result", data={"titles": [r['title'] for r in results]})
        
        context_text = ""
        for p in results:
            context_text += f"Title: {p['title']}\n"
            context_text += f"Solution: {p['primary_match']['content']}\n"
            context_text += f"Data: {p['context']['description_data']}\n"
            context_text += f"Rationale: {p['context']['description_rationale']}\n\n"
            
        memo_prompt = f"""
        You are a Method Specialist.
        Direction: "{direction}"
        Feedback to address: "{feedback if feedback else 'None'}"
        
        Evidence Found:
        {context_text}
        
        Write a detailed Memo.
        
        Output JSON:
        {{
            "direction": "{direction}",
            "content": "Detailed analysis of the methods found",
            "visual_encodings": "Specific encodings used",
            "raw_evidence": "{str(context_text).replace('"', "'")}"
        }}
        """
        self.log("Synthesizing Memo...", type="thinking", data={"evidence": context_text, "prompt": memo_prompt})
        response = self.llm.chat_complete_json("You are a method specialist.", memo_prompt)
        response['_retrieved_papers'] = results
        return response

    def find_new_material(self, direction: str, previous_evidence: str) -> Dict[str, Any]:
        self.log(f"Finding NEW material for: {direction}")
        # Search with a slightly different query or just exclude previous titles?
        # For simplicity, we just search again and hope for different results or just pick different ones?
        # Better: Search for "alternative" or "advanced" aspects.
        query = f"{direction} advanced alternative methods"
        self.log(f"Searching for new material: '{query}'...", type="tool_call", data={"tool": "VisRetriever.search_and_expand", "query": query})
        
        results = self.retriever.search_and_expand(
            query=query,
            search_field="description_solution",
            expand_fields=["description_data"],
            n_results=5
        )
        self.log(f"Found {len(results)} potential new papers.", type="tool_result", data={"titles": [r['title'] for r in results]})
        
        new_context = ""
        for p in results:
            # Simple dedup check (very naive)
            if p['title'] not in previous_evidence:
                new_context += f"Title: {p['title']}\n"
                new_context += f"Solution: {p['primary_match']['content']}\n\n"
        
        return {
            "context_text": new_context,
            "papers": results
        }

class CriticalReviewer(BaseAgent):
    """
    Role: Critique the findings. STRICT.
    """
    def __init__(self, event_callback=None):
        super().__init__(name="Critical Reviewer", event_callback=event_callback)
        self.retriever = VisRetriever()

    def critique(self, direction: str, memo: Dict[str, Any]) -> Dict[str, Any]:
        content = memo['content']
        self.log(f"Critiquing approach: {direction}")
        
        # Search for limitations
        query = f"{direction} limitations scalability clutter issues"
        self.log(f"Searching for limitations/critiques...", type="tool_call", data={"tool": "VisRetriever.search_and_expand", "query": query})
        results = self.retriever.search_and_expand(
            query=query,
            search_field="description_critique",
            expand_fields=["description_evaluation"],
            n_results=3
        )
        self.log(f"Found {len(results)} critique sources.", type="tool_result", data={"titles": [r['title'] for r in results]})
        
        critique_text = ""
        for p in results:
            critique_text += f"Title: {p['title']}\n"
            critique_text += f"Critique: {p['primary_match']['content']}\n"
            
        review_prompt = f"""
        You are a Critical Reviewer. Be VERY STRICT.
        Specialist Content: "{content[:1000]}..."
        
        Database Evidence of Limitations:
        {critique_text}
        
        Evaluate the Specialist's work.
        1. Did they cover enough depth?
        2. Did they acknowledge limitations found in the database?
        
        Output JSON:
        {{
            "score": number, // 0-10. < 8 means REJECT.
            "blocking_issues": ["issue1", "issue2"], // If score < 8
            "critique_summary": "Summary of your critique",
            "raw_critique_evidence": "{str(critique_text).replace('"', "'")}"
        }}
        """
        self.log("Evaluating...", type="thinking", data={"evidence": critique_text, "prompt": review_prompt})
        return self.llm.chat_complete_json("You are a strict reviewer.", review_prompt)

class ReportWriter(BaseAgent):
    """
    Role: Synthesize reports (Interim and Final).
    """
    def __init__(self, event_callback=None):
        super().__init__(name="Report Writer", event_callback=event_callback)

    def revise_memo(self, original_memo: Dict[str, Any], new_evidence_data: Dict[str, Any]) -> Dict[str, Any]:
        self.log("Revising memo with new evidence...")
        new_text = new_evidence_data['context_text']
        new_papers = new_evidence_data['papers']
        
        prompt = f"""
        You are a Report Writer tasked with revising a Specialist's Memo.
        
        Original Memo:
        {original_memo['content']}
        
        New Evidence Found:
        {new_text}
        
        Task: Incorporate the new evidence to strengthen the memo. 
        Keep the same JSON structure.
        
        Output JSON:
        {{
            "direction": "{original_memo['direction']}",
            "content": "Revised content...",
            "visual_encodings": "{original_memo['visual_encodings']}",
            "raw_evidence": "{original_memo['raw_evidence']} \n\n NEW EVIDENCE: \n {str(new_text).replace('"', "'")}"
        }}
        """
        response = self.llm.chat_complete_json("You are a skilled editor.", prompt)
        # Merge papers
        response['_retrieved_papers'] = original_memo.get('_retrieved_papers', []) + new_papers
        return response

    def _prepare_references(self, memos: List[Dict[str, Any]]) -> tuple[str, Dict[str, Any]]:
        all_papers = []
        seen_titles = set()
        
        def add_papers(papers):
            for p in papers:
                if p['title'] not in seen_titles:
                    all_papers.append(p)
                    seen_titles.add(p['title'])

        for m in memos:
            add_papers(m.get('_retrieved_papers', []))
            
        ref_text = ""
        references = {}
        for i, p in enumerate(all_papers):
            ref_id = i + 1
            references[str(ref_id)] = p
            ref_text += f"[{ref_id}] {p['title']} (Year: {p['metadata'].get('year', 'N/A')})\n"
            
        return ref_text, references

    def write_interim_report(self, phase: str, memos: List[Dict[str, Any]]) -> Dict[str, Any]:
        self.log(f"Writing interim report for phase: {phase}")
        
        ref_text, references = self._prepare_references(memos)
        
        combined_input = ""
        for i, memo in enumerate(memos):
            # Handle different memo types (Specialist vs Scout)
            title = memo.get('direction', "Broad Scan Overview")
            content = memo.get('content', memo.get('overview', ''))
            
            # Scout data might have key_themes
            if 'key_themes' in memo:
                content += f"\nKey Themes: {', '.join(memo['key_themes'])}"
            
            evidence = str(memo.get('raw_evidence', ''))
            
            combined_input += f"### {title}\n"
            combined_input += f"Content: {content}\n"
            combined_input += f"Evidence: {evidence[:5000]}\n\n"

        prompt = f"""
        Write a brief interim report for the phase "{phase}".
        Structure: Summary of findings -> Key insights.
        
        CRITICAL CONSTRAINT: You MUST use numbered citations [1], [2], etc. corresponding to the Reference List below.
        Every claim must be backed by a citation.
        
        Reference List:
        {ref_text}
        
        Input Data:
        {combined_input}
        """
        
        content = self.llm.chat_complete("You are a report writer.", prompt)
        return {"content": content, "references": references}

    def write_final_report(self, memos: List[Dict[str, Any]], critiques: List[Dict[str, Any]]) -> Dict[str, Any]:
        self.log("Synthesizing Final Report with Citations...")
        
        ref_text, references = self._prepare_references(memos)

        combined_input = ""
        for i, memo in enumerate(memos):
            critique = critiques[i] if i < len(critiques) else None
            
            combined_input += f"### Approach {i+1}: {memo['direction']}\n"
            combined_input += f"Content: {memo['content']}\n"
            combined_input += f"Evidence: {str(memo['raw_evidence'])[:10000]}\n"
            if critique:
                combined_input += f"Critique: {critique['critique_summary']}\n"
                combined_input += f"Critique Evidence: {str(critique.get('raw_critique_evidence', ''))[:5000]}\n"
            combined_input += "\n"
            
        prompt = f"""
        Write a rigorous survey report.
        Structure: Problem -> Approaches (Pros/Cons) -> Recommendation.
        
        CRITICAL CONSTRAINT: You MUST use numbered citations [1], [2], etc. corresponding to the Reference List below.
        Every claim must be backed by a citation.
        
        Reference List:
        {ref_text}
        
        Input Data:
        {combined_input}
        """
        
        report_content = self.llm.chat_complete("You are an academic report writer.", prompt)
        
        return {
            "content": report_content,
            "references": references
        }
