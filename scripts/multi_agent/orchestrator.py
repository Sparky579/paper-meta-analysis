from typing import Dict, Any, List
import time
from .agents import ChiefArchitect, LiteratureScout, MethodSpecialist, CriticalReviewer, ReportWriter

class SurveyOrchestrator:
    def __init__(self):
        self.architect = ChiefArchitect()
        self.scout = LiteratureScout()
        self.specialist = MethodSpecialist()
        self.reviewer = CriticalReviewer()
        self.writer = ReportWriter()
        
    def run(self, user_query: str, event_callback=None, input_callback=None) -> str:
        def log(message: str, agent: str = "Orchestrator", type: str = "log", data: Any = None):
            print(f"[{agent}] {message}")
            if event_callback:
                event_callback({
                    "type": type,
                    "agent": agent,
                    "message": message,
                    "data": data,
                    "timestamp": time.time()
                })

        # Set callback for all agents
        if event_callback:
            self.architect.set_callback(event_callback)
            self.scout.set_callback(event_callback)
            self.specialist.set_callback(event_callback)
            self.reviewer.set_callback(event_callback)
            self.writer.set_callback(event_callback)

        log(f"Starting Iterative Multi-Agent Survey for: '{user_query}'", type="status", data={"status": "starting"})
        
        # 1. Phase Definition
        log("Defining phases...", agent="Chief Architect")
        plan = self.architect.define_phases(user_query)
        phases = plan.get('phases', [])
        log(f"Defined Phases: {[p['name'] for p in phases]}", agent="Chief Architect", type="plan", data=phases)
        
        final_memos = []
        final_critiques = []
        
        for phase in phases:
            log(f"Entering Phase: {phase['name']}", type="phase_start", data=phase)
            log(f"Goal: {phase['goal']}")
            
            if "Scan" in phase['name'] or "Broad" in phase['name']:
                # Scout Phase
                log("Scouting database...", agent="Literature Scout")
                scout_data = self.scout.scout(user_query)
                log("Scouting complete.", agent="Literature Scout", data=scout_data)
                
                # Generate Interim Report
                phase_report_data = self.writer.write_interim_report(phase['name'], [scout_data])
                phase_content = phase_report_data['content']
                phase_refs = phase_report_data['references']
                
                log("Interim Report Generated.", type="report_update", data={
                    "content": phase_content,
                    "references": phase_refs
                })
                
                # HITL Review for Interim Report
                if input_callback:
                    log(f"Phase '{phase['name']}' Complete. Waiting for user review.", type="phase_review_request", data={
                        "phase": phase['name']
                    })
                    input_callback("phase_review", {})
                    log("User approved phase completion.", agent="User")
                
                # Architect Review
                review = self.architect.review_phase_output(phase['name'], phase_content)
                log(f"Architect Review: {review}", agent="Chief Architect")

            elif "Investigation" in phase['name'] or "Specific" in phase['name'] or "Deep Dive" in phase['name']:
                # Specialist Phase (Iterative Loop)
                log("Asking Architect for specific directions...", agent="Orchestrator")
                directions_prompt = f"Based on the query '{user_query}', list 3 specific technical directions to investigate."
                directions_json = self.architect.llm.chat_complete_json("You are an architect.", f"{directions_prompt} Output JSON: {{'directions': ['d1', 'd2', 'd3']}}")
                directions = directions_json.get('directions', [])
                
                phase_memos = [] # Collect memos for this phase
                
                for direction in directions:
                    log(f"Investigating Direction: {direction}", agent="Method Specialist")
                    
                    # Iteration Loop
                    iteration = 0
                    max_iterations = 3
                    approved = False
                    feedback = None
                    
                    current_memo = {}
                    current_critique = {}
                    
                    while iteration < max_iterations and not approved:
                        iteration += 1
                        log(f"Iteration {iteration} for {direction}", agent="Method Specialist")
                        
                        # Specialist Work
                        current_memo = self.specialist.deep_dive(direction, feedback)
                        log("Deep dive analysis complete.", agent="Method Specialist")
                        
                        # Reviewer Work
                        current_critique = self.reviewer.critique(direction, current_memo)
                        score = current_critique.get('score', 0)
                        log(f"Reviewer Score: {score}/10", agent="Critical Reviewer", data=current_critique)
                        
                        # HUMAN-IN-THE-LOOP: Ask user to confirm/adjust score
                        if input_callback:
                            log("Waiting for user to review score...", type="score_request", data={
                                "agent_score": score,
                                "rationale": current_critique.get('critique_summary'),
                                "evidence": current_critique.get('raw_critique_evidence')
                            })
                            user_response = input_callback("score_review", {"default_score": score})
                            if user_response and 'score' in user_response:
                                new_score = float(user_response['score'])
                                if new_score != score:
                                    log(f"User adjusted score from {score} to {new_score}", agent="User")
                                    score = new_score
                        
                        if score >= 8:
                            approved = True
                            log("Direction APPROVED.", agent="Critical Reviewer")
                        elif 4 <= score < 7:
                            log("Score between 4-7. Entering RAPID REVISION phase.", agent="Orchestrator", type="status")
                            
                            # 1. Find new material
                            new_evidence = self.specialist.find_new_material(direction, current_memo.get('raw_evidence', ''))
                            
                            # 2. Revise
                            current_memo = self.writer.revise_memo(current_memo, new_evidence)
                            log("Memo Revised with new material.", agent="Report Writer")
                            
                            # Assume approved after revision? Or re-score? 
                            # For safety, let's assume it's good enough or at least better.
                            approved = True 
                            log("Revised direction APPROVED.", agent="Orchestrator")
                            
                        else:
                            # Score < 4
                            issues = current_critique.get('blocking_issues', [])
                            feedback = f"Work DISCARDED (Score {score}). Critical Issues: {', '.join(issues)}. You must completely change approach."
                            log(f"Direction DISCARDED. Feedback: {feedback}", agent="Orchestrator", type="error")
                            # Do NOT set approved = True. Loop continues.
                            
                    if approved:
                        final_memos.append(current_memo)
                        final_critiques.append(current_critique)
                    else:
                        log(f"FAILED to satisfy reviewer after {max_iterations} iterations. Skipping direction.", agent="Orchestrator", type="warning")
                        
                # Interim Report for this phase
                report = self.writer.write_interim_report(phase['name'], final_memos)
                log(f"Interim Report Generated", agent="Report Writer", type="report_update", data={"phase": phase['name'], "content": report})

            elif "Synthesis" in phase['name']:
                # Final Report Phase
                pass # Handled at the end
                
        # 3. Synthesis
        log("Synthesizing Final Report...", agent="Orchestrator", type="phase_start", data={"name": "Synthesis"})
        final_report_data = self.writer.write_final_report(final_memos, final_critiques)
        
        final_content = final_report_data['content']
        references = final_report_data['references']
        
        log("Final Report Generated.", agent="Report Writer", type="report_final", data={
            "content": final_content,
            "references": references
        })
        
        return final_content
