import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import { Terminal, BookOpen, User, CheckCircle, AlertCircle, Play, Pause, MessageSquare, Eye } from 'lucide-react';

function App() {
  const [query, setQuery] = useState('');
  const [logs, setLogs] = useState([]);
  const [status, setStatus] = useState('idle'); // idle, running, paused
  const [phases, setPhases] = useState([]);
  const [currentPhase, setCurrentPhase] = useState(null);
  const [reportContent, setReportContent] = useState('');
  const [references, setReferences] = useState({}); // { "1": { title, metadata } }
  const [agents, setAgents] = useState({
    "Chief Architect": "idle",
    "Literature Scout": "idle",
    "Method Specialist": "idle",
    "Critical Reviewer": "idle",
    "Report Writer": "idle",
    "Orchestrator": "idle"
  });

  // Human-in-the-loop State
  const [scoreRequest, setScoreRequest] = useState(null); // { agent_score, rationale, evidence }
  const [userScore, setUserScore] = useState(0);
  const [isModalMinimized, setIsModalMinimized] = useState(false); // Added for modal minimization
  const [phaseReviewRequest, setPhaseReviewRequest] = useState(null); // { phase }

  // Transparency State
  const [hoveredLog, setHoveredLog] = useState(null);

  const ws = useRef(null);
  const logsEndRef = useRef(null);

  useEffect(() => {
    ws.current = new WebSocket('ws://localhost:8000/ws');
    ws.current.onopen = () => console.log("Connected to WS");
    ws.current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      handleEvent(data);
    };
    return () => ws.current.close();
  }, []);

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const handleEvent = (event) => {
    setLogs(prev => [...prev, event]);

    if (event.agent) {
      setAgents(prev => ({ ...prev, [event.agent]: "working" }));
      setTimeout(() => {
        setAgents(prev => ({ ...prev, [event.agent]: "idle" }));
      }, 1000);
    }

    if (event.type === 'plan') setPhases(event.data);
    if (event.type === 'phase_start') setCurrentPhase(event.data.name);

    if (event.type === 'report_update') {
      setReportContent(event.data.content);
      if (event.data.references) setReferences(event.data.references);
    }
    if (event.type === 'report_final') {
      setReportContent(event.data.content);
      setReferences(event.data.references || {});
    }

    if (event.type === 'score_request') {
      setScoreRequest(event.data);
      setUserScore(event.data.agent_score);
    }

    if (event.type === 'phase_review_request') {
      setPhaseReviewRequest(event.data);
    }
  };

  const startSurvey = async () => {
    setStatus('running');
    setLogs([]);
    setPhases([]);
    setReportContent('');
    setReferences({}); // Clear references on new survey
    await fetch('http://localhost:8000/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query })
    });
  };

  const submitScore = async () => {
    await fetch('http://localhost:8000/submit_feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ score: parseFloat(userScore) })
    });
    setScoreRequest(null);
    setIsModalMinimized(false); // Reset minimization state
  };

  const submitPhaseReview = async () => {
    await fetch('http://localhost:8000/submit_feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: "continue" })
    });
    setPhaseReviewRequest(null);
  };

  // Custom Link Component for Citations
  const CitationLink = ({ href, children }) => {
    if (href && href.startsWith('#citation-')) {
      const id = href.replace('#citation-', '');
      const ref = references[id];
      const [showTooltip, setShowTooltip] = useState(false);

      return (
        <span className="relative inline-block" onMouseEnter={() => setShowTooltip(true)} onMouseLeave={() => setShowTooltip(false)}>
          <span className="text-blue-400 cursor-help font-bold">{children}</span>
          {showTooltip && ref && (
            <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-64 bg-gray-800 border border-blue-500 p-3 rounded shadow-xl z-50 text-xs">
              <div className="font-bold text-blue-300 mb-1">{ref.title}</div>
              <div className="text-gray-400">Year: {ref.metadata?.year || 'N/A'}</div>
              <div className="text-gray-500 mt-1 truncate">{ref.metadata?.venue || 'Unknown Venue'}</div>
            </div>
          )}
        </span>
      );
    }
    return <a href={href} className="text-blue-500 hover:underline">{children}</a>;
  };

  // Pre-process content to turn [N] into links
  const processedContent = reportContent.replace(/\[(\d+)\]/g, '[$&](#citation-$1)');

  return (
    <div className="flex h-screen bg-gray-900 text-white font-sans overflow-hidden relative">

      {/* Score Review Modal */}
      {scoreRequest && (
        isModalMinimized ? (
          <div className="absolute bottom-4 right-4 z-50 bg-blue-600 p-4 rounded-lg shadow-xl flex items-center gap-4 cursor-pointer hover:bg-blue-500 transition-all" onClick={() => setIsModalMinimized(false)}>
            <User className="animate-pulse" />
            <div>
              <div className="font-bold text-sm">Review Pending</div>
              <div className="text-xs opacity-80">Agent Score: {scoreRequest.agent_score}</div>
            </div>
          </div>
        ) : (
          <div className="absolute inset-0 bg-black/80 z-50 flex items-center justify-center p-4">
            <div className="bg-gray-800 p-6 rounded-lg max-w-2xl w-full border border-blue-500 shadow-2xl relative">
              <button
                onClick={() => setIsModalMinimized(true)}
                className="absolute top-4 right-4 text-gray-400 hover:text-white"
              >
                Minimize
              </button>
              <h2 className="text-xl font-bold mb-4 flex items-center gap-2 text-blue-400">
                <User /> Human Review Required
              </h2>
              <div className="mb-4 space-y-3">
                <div className="bg-gray-900 p-3 rounded">
                  <span className="text-gray-400 text-xs uppercase">Reviewer Rationale</span>
                  <p className="text-sm mt-1">{scoreRequest.rationale}</p>
                </div>
                <div className="bg-gray-900 p-3 rounded max-h-40 overflow-y-auto">
                  <span className="text-gray-400 text-xs uppercase">Evidence</span>
                  <p className="text-xs font-mono mt-1 text-gray-300 whitespace-pre-wrap">{scoreRequest.evidence}</p>
                </div>
              </div>

              <div className="flex items-center gap-4 mb-6">
                <div className="flex-1">
                  <label className="block text-sm text-gray-400 mb-1">Agent Score</label>
                  <div className="text-2xl font-bold text-gray-500">{scoreRequest.agent_score}</div>
                </div>
                <div className="flex-1">
                  <label className="block text-sm text-blue-400 mb-1">Your Score (0-10)</label>
                  <input
                    type="number"
                    step="0.1"
                    max="10"
                    min="0"
                    value={userScore}
                    onChange={(e) => setUserScore(e.target.value)}
                    className="w-full bg-gray-700 border border-blue-500 rounded px-3 py-2 text-xl font-bold focus:outline-none"
                  />
                </div>
              </div>

              <button
                onClick={submitScore}
                className="w-full bg-blue-600 hover:bg-blue-500 py-3 rounded font-bold transition-colors"
              >
                Confirm Score & Continue
              </button>
            </div>
          </div>
        )
      )}

      {/* Phase Review Modal */}
      {phaseReviewRequest && (
        <div className="absolute inset-0 bg-black/80 z-50 flex items-center justify-center p-4">
          <div className="bg-gray-800 p-6 rounded-lg max-w-md w-full border border-green-500 shadow-2xl text-center">
            <CheckCircle className="mx-auto text-green-400 mb-4" size={48} />
            <h2 className="text-xl font-bold mb-2">Phase Complete</h2>
            <p className="text-gray-300 mb-6">
              Phase <span className="text-blue-400 font-bold">{phaseReviewRequest.phase}</span> is complete.
              <br />
              Please review the Interim Report.
            </p>
            <button
              onClick={submitPhaseReview}
              className="w-full bg-green-600 hover:bg-green-500 py-3 rounded font-bold transition-colors"
            >
              Approve & Continue
            </button>
          </div>
        </div>
      )}

      {/* Left Column: Nav & Status */}
      <div className="w-1/4 border-r border-gray-700 p-4 flex flex-col gap-6 bg-gray-800/50 backdrop-blur">
        <div>
          <h1 className="text-xl font-bold mb-4 flex items-center gap-2">
            <BookOpen className="text-blue-400" /> AI Survey Agent
          </h1>
          <div className="flex gap-2 mb-4">
            <input
              className="bg-gray-700 rounded px-3 py-2 w-full text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="Enter research topic..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button
              onClick={startSurvey}
              disabled={status === 'running'}
              className="bg-blue-600 hover:bg-blue-500 px-3 py-2 rounded disabled:opacity-50"
            >
              <Play size={16} />
            </button>
          </div>
        </div>

        {/* Phases Tree */}
        <div className="flex-1 overflow-y-auto min-h-0">
          <h3 className="text-sm font-semibold text-gray-400 mb-2 uppercase tracking-wider">Research Plan</h3>
          <div className="space-y-2">
            {phases.map((p, i) => (
              <div key={i} className={`p-2 rounded ${currentPhase === p.name ? 'bg-blue-900/50 border border-blue-500' : 'bg-gray-800'} `}>
                <div className="text-sm font-medium">{p.name}</div>
                <div className="text-xs text-gray-400">{p.goal}</div>
              </div>
            ))}
            {phases.length === 0 && <div className="text-gray-500 text-sm italic">Waiting for plan...</div>}
          </div>
        </div>

        {/* Agent Status */}
        <div>
          <h3 className="text-sm font-semibold text-gray-400 mb-2 uppercase tracking-wider">Agent Team</h3>
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(agents).map(([name, state]) => (
              <div key={name} className="flex items-center gap-2 text-xs p-2 bg-gray-800 rounded">
                <div className={`w-2 h-2 rounded-full ${state === 'working' ? 'bg-green-400 animate-pulse' : 'bg-gray-600'} `} />
                {name}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Middle Column: Workspace */}
      <div className="w-1/2 p-6 overflow-y-auto bg-gray-900">
        <div className="mb-4 flex justify-between items-center">
          <h2 className="text-lg font-semibold">Live Report Draft</h2>
          <div className="text-xs text-gray-400">
            {reportContent ? "Drafting..." : "Waiting for content..."}
          </div>
        </div>
        <div className="prose prose-invert max-w-none bg-gray-800/30 p-6 rounded-lg min-h-[500px]">
          <ReactMarkdown components={{ a: CitationLink }}>{processedContent}</ReactMarkdown>
        </div>

        {/* Feedback Input */}
        <div className="mt-4 flex gap-2">
          <input
            className="bg-gray-800 rounded px-4 py-3 w-full text-sm focus:outline-none focus:ring-1 focus:ring-blue-500"
            placeholder="Provide feedback to the agents..."
          />
          <button className="bg-gray-700 hover:bg-gray-600 px-4 py-2 rounded">
            <MessageSquare size={18} />
          </button>
        </div>
      </div>

      {/* Right Column: Console */}
      <div className="w-1/4 border-l border-gray-700 p-4 bg-black flex flex-col relative">
        <h3 className="text-sm font-semibold text-gray-400 mb-2 flex items-center gap-2">
          <Terminal size={14} /> System Console
        </h3>
        <div className="flex-1 overflow-y-auto font-mono text-xs space-y-2 min-h-0">
          {logs.map((log, i) => (
            <div
              key={i}
              className="border-b border-gray-800 pb-1 mb-1 group relative cursor-pointer hover:bg-gray-900/50 p-1 rounded"
              onMouseEnter={() => log.data && setHoveredLog(log)}
              onMouseLeave={() => setHoveredLog(null)}
            >
              <span className="text-blue-400">[{log.agent}]</span> <span className="text-gray-300">{log.message}</span>
              {log.data && (
                <Eye size={12} className="inline ml-2 text-gray-600 opacity-0 group-hover:opacity-100" />
              )}
            </div>
          ))}
          <div ref={logsEndRef} />
        </div>

        {/* Context Popover */}
        {hoveredLog && hoveredLog.data && (
          <div className="absolute bottom-4 right-full mr-2 w-96 bg-gray-800 border border-gray-600 rounded shadow-xl p-4 z-50 max-h-[80vh] overflow-y-auto">
            <h4 className="text-xs font-bold text-blue-400 mb-2 uppercase border-b border-gray-700 pb-1">
              Context: {hoveredLog.agent}
            </h4>
            <pre className="text-xs text-gray-300 whitespace-pre-wrap font-mono">
              {JSON.stringify(hoveredLog.data, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
