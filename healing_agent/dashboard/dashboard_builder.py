"""
Dashboard Builder
Orchestrates all analysis components and generates the interactive dashboard.
"""

import os
import json
import datetime
import webbrowser
from typing import Dict, Any, List, Optional
from pathlib import Path


class DashboardBuilder:
    """
    Builds the enhanced interactive dashboard with 4-layer analysis.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize dashboard builder.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.dashboard_config = config.get('DASHBOARD_CONFIG', {})
        self.debug = config.get('DEBUG', False)
    
    def build(
        self,
        context: Dict[str, Any],
        candidates: List,
        scores: List,
        winner,
        winner_score,
        analysis_results: Dict[str, Any]
    ) -> Optional[str]:
        """
        Build the complete interactive dashboard.
        
        Args:
            context: Exception context
            candidates: List of candidate patches
            scores: List of candidate scores
            winner: Winning candidate
            winner_score: Winner's score
            analysis_results: Dictionary containing all analysis results:
                - semantic_analysis: Dict of candidate_id -> semantic results
                - complexity_analysis: Dict of candidate_id -> complexity results
                - logic_interpretation: Dict of candidate_id -> logic results
                - algorithm: Dict of candidate_id -> algorithm steps
                
        Returns:
            Path to generated dashboard or None on failure
        """
        try:
            if not self.dashboard_config.get('enabled', True):
                return None
            
            if self.debug:
                print("♣ Building enhanced interactive dashboard...")
            
            # Create output directory
            output_dir = self._create_output_directory(context)
            if not output_dir:
                return None
            
            # Prepare dashboard data
            dashboard_data = self._prepare_dashboard_data(
                context, candidates, scores, winner, winner_score, analysis_results
            )
            
            # Save data.json
            data_path = os.path.join(output_dir, 'data.json')
            with open(data_path, 'w', encoding='utf-8') as f:
                json.dump(dashboard_data, f, indent=2)
            
            # Generate HTML
            html_path = self._generate_html(output_dir, dashboard_data)
            
            # Generate CSS
            self._generate_css(output_dir)
            
            # Generate JavaScript
            self._generate_js(output_dir)
            
            # Open in browser if configured
            if self.dashboard_config.get('auto_open', True):
                self._open_in_browser(html_path)
            
            if self.debug:
                print(f"♣ Dashboard generated: {html_path}")
            
            return html_path
            
        except Exception as e:
            if self.debug:
                print(f"♣ Dashboard generation error: {e}")
                import traceback
                traceback.print_exc()
            return None
    
    def _create_output_directory(self, context: Dict[str, Any]) -> Optional[str]:
        """Create timestamped output directory."""
        try:
            base_dir = self.dashboard_config.get('output_dir', '_healing_agent_dashboards')
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            function_name = context.get('function_info', {}).get('name', 'unknown')
            
            output_dir = os.path.join(base_dir, f"{timestamp}_{function_name}")
            os.makedirs(output_dir, exist_ok=True)
            
            return output_dir
        except Exception as e:
            if self.debug:
                print(f"♣ Error creating output directory: {e}")
            return None
    
    def _prepare_dashboard_data(
        self,
        context: Dict[str, Any],
        candidates: List,
        scores: List,
        winner,
        winner_score,
        analysis_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Prepare all data for the dashboard."""
        
        function_name = context.get('function_info', {}).get('name', 'unknown')
        original_code = context.get('function_info', {}).get('source_code', '')
        error_info = context.get('error', {})
        
        # Find winner index
        winner_index = candidates.index(winner) if winner in candidates else 0
        
        # Prepare candidate data
        candidates_data = []
        for i, (candidate, score) in enumerate(zip(candidates, scores)):
            candidate_data = {
                'id': i,
                'strategy': candidate.strategy.name,
                'code': candidate.code,
                'is_winner': (i == winner_index),
                'scores': {
                    'semantic': score.exception_score,  # Reused field
                    'complexity': score.complexity_score,
                    'logic': score.similarity_score,    # Reused field
                    'test': score.test_score,
                    'total': score.total_score
                },
                'analysis': {}
            }
            
            # Add analysis results
            if 'semantic_analysis' in analysis_results:
                candidate_data['analysis']['semantic'] = analysis_results['semantic_analysis'].get(i, {})
            
            if 'complexity_analysis' in analysis_results:
                candidate_data['analysis']['complexity'] = analysis_results['complexity_analysis'].get(i, {})
            
            if 'logic_interpretation' in analysis_results:
                candidate_data['analysis']['logic'] = analysis_results['logic_interpretation'].get(i, {})
            
            if 'algorithm' in analysis_results:
                candidate_data['analysis']['algorithm'] = analysis_results['algorithm'].get(i, {})
            
            candidates_data.append(candidate_data)
        
        # Prepare dashboard data
        dashboard_data = {
            'metadata': {
                'timestamp': datetime.datetime.now().isoformat(),
                'function_name': function_name,
                'error_type': error_info.get('type', 'Unknown'),
                'error_message': error_info.get('message', '')
            },
            'original_code': original_code,
            'candidates': candidates_data,
            'winner': {
                'index': winner_index,
                'strategy': winner.strategy.name,
                'score': winner_score.total_score
            },
            'config': {
                'theme': self.dashboard_config.get('theme', 'light'),
                'draggable': self.dashboard_config.get('draggable_panels', True),
                'enable_rethink': self.dashboard_config.get('enable_rethink', True)
            }
        }
        
        return dashboard_data
    
    def _generate_html(self, output_dir: str, data: Dict[str, Any]) -> str:
        """Generate the main HTML file."""
        html_path = os.path.join(output_dir, 'index.html')
        
        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Healing Agent Dashboard - {data['metadata']['function_name']}</title>
    <link rel="stylesheet" href="dashboard.css">
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/prism.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/components/prism-python.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/themes/prism-tomorrow.min.css">
</head>
<body>
    <div class="dashboard-container">
        <!-- Header -->
        <header class="dashboard-header">
            <h1>🏥 Healing Agent Dashboard</h1>
            <div class="header-info">
                <span class="function-name">{data['metadata']['function_name']}</span>
                <span class="timestamp">{data['metadata']['timestamp']}</span>
            </div>
        </header>

        <!-- Main Grid -->
        <div class="dashboard-grid" id="dashboardGrid">
            <!-- Panel 1: Winner Highlight -->
            <div class="panel panel-winner" data-panel="winner">
                <div class="panel-header">
                    <h2>🏆 Winner: {data['winner']['strategy'].title()} Strategy</h2>
                    <button class="panel-toggle">−</button>
                </div>
                <div class="panel-content">
                    <div class="winner-score">Score: {data['winner']['score']:.3f}</div>
                    <div class="winner-info" id="winnerInfo"></div>
                </div>
            </div>

            <!-- Panel 2: Algorithm Summary -->
            <div class="panel panel-algorithm" data-panel="algorithm">
                <div class="panel-header">
                    <h2>📝 Algorithm (Step-by-Step)</h2>
                    <button class="panel-toggle">−</button>
                </div>
                <div class="panel-content">
                    <div id="algorithmSteps"></div>
                </div>
            </div>

            <!-- Panel 3: Complexity Analysis -->
            <div class="panel panel-complexity" data-panel="complexity">
                <div class="panel-header">
                    <h2>📊 Complexity Analysis</h2>
                    <button class="panel-toggle">−</button>
                </div>
                <div class="panel-content">
                    <canvas id="complexityChart"></canvas>
                    <div id="complexityDetails"></div>
                </div>
            </div>

            <!-- Panel 4: AI Logic Interpretation -->
            <div class="panel panel-logic" data-panel="logic">
                <div class="panel-header">
                    <h2>🤖 AI Logic Interpretation</h2>
                    <button class="panel-toggle">−</button>
                </div>
                <div class="panel-content">
                    <div id="logicInterpretation"></div>
                    <div class="match-indicator" id="matchIndicator"></div>
                </div>
            </div>

            <!-- Panel 5: Rethink Feature -->
            <div class="panel panel-rethink" data-panel="rethink">
                <div class="panel-header">
                    <h2>🔄 Rethink Solution</h2>
                    <button class="panel-toggle">−</button>
                </div>
                <div class="panel-content">
                    <p style="margin-bottom:10px">Not satisfied with the fix? Describe what you want and regenerate.</p>
                    <div style="background:#f0f4ff;border:1px solid #c7d2fe;border-radius:6px;padding:10px;margin-bottom:12px;font-size:0.85em">
                        <strong>⚡ Start the rethink server first:</strong><br>
                        <code style="background:#e8edff;padding:2px 6px;border-radius:3px">python -m healing_agent.server</code>
                    </div>
                    <textarea id="userGoal" placeholder="Describe what you want the function to do differently..."></textarea>
                    <button id="rethinkButton" class="btn-rethink">Rethink Solution</button>
                    <div id="rethinkStatus"></div>
                </div>
            </div>

            <!-- Panel 6: Healing Process -->
            <div class="panel panel-process" data-panel="process">
                <div class="panel-header">
                    <h2>⚕️ Healing Process</h2>
                    <button class="panel-toggle">−</button>
                </div>
                <div class="panel-content">
                    <div class="process-timeline" id="processTimeline"></div>
                    <div class="candidates-comparison" id="candidatesComparison"></div>
                </div>
            </div>

            <!-- Panel 7: Code Diff Viewer -->
            <div class="panel panel-diff" data-panel="diff" style="grid-column: span 2;">
                <div class="panel-header">
                    <h2>🔍 Candidate Code Differences</h2>
                    <button class="panel-toggle">−</button>
                </div>
                <div class="panel-content">
                    <div class="diff-controls">
                        <label>View changes for: </label>
                        <select id="diffCandidateSelect"></select>
                    </div>
                    <div id="diffOutput"></div>
                </div>
            </div>
        </div>
    </div>

    <script src="dashboard.js"></script>
    <script>
        // Initialize dashboard with data when DOM is ready
        dashboardData = {json.dumps(data, indent=2)};
        
        if (document.readyState === 'loading') {{
            document.addEventListener('DOMContentLoaded', function() {{
                initDashboard(dashboardData);
            }});
        }} else {{
            // DOM already loaded
            initDashboard(dashboardData);
        }}
    </script>
</body>
</html>"""
        
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return html_path
    
    def _generate_css(self, output_dir: str):
        """Generate CSS file."""
        css_path = os.path.join(output_dir, 'dashboard.css')
        
        theme = self.dashboard_config.get('theme', 'light')
        
        if theme == 'dark':
            bg_color = '#1e1e1e'
            text_color = '#e0e0e0'
            panel_bg = '#2d2d2d'
            border_color = '#444'
        else:
            bg_color = '#f5f5f5'
            text_color = '#333'
            panel_bg = '#ffffff'
            border_color = '#ddd'
        
        css_content = f"""* {{
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}}

body {{
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background-color: {bg_color};
    color: {text_color};
    line-height: 1.6;
}}

.dashboard-container {{
    max-width: 1800px;
    margin: 0 auto;
    padding: 20px;
}}

.dashboard-header {{
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 30px;
    border-radius: 10px;
    margin-bottom: 30px;
    box-shadow: 0 4px 6px rgba(0,0,0,0.1);
}}

.dashboard-header h1 {{
    font-size: 2.5em;
    margin-bottom: 10px;
}}

.header-info {{
    display: flex;
    gap: 20px;
    font-size: 1.1em;
}}

.function-name {{
    font-weight: bold;
    background: rgba(255,255,255,0.2);
    padding: 5px 15px;
    border-radius: 5px;
}}

.dashboard-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(500px, 1fr));
    gap: 20px;
}}

.panel {{
    background: {panel_bg};
    border: 1px solid {border_color};
    border-radius: 10px;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    overflow: hidden;
    transition: transform 0.2s, box-shadow 0.2s;
}}

.panel:hover {{
    transform: translateY(-2px);
    box-shadow: 0 4px 8px rgba(0,0,0,0.15);
}}

.panel-header {{
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 15px 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    cursor: move;
}}

.panel-header h2 {{
    font-size: 1.3em;
    font-weight: 600;
}}

.panel-toggle {{
    background: rgba(255,255,255,0.2);
    border: none;
    color: white;
    font-size: 1.5em;
    cursor: pointer;
    padding: 0 10px;
    border-radius: 5px;
}}

.panel-toggle:hover {{
    background: rgba(255,255,255,0.3);
}}

.panel-content {{
    padding: 20px;
}}

.panel-winner {{
    grid-column: span 2;
}}

.winner-score {{
    font-size: 2em;
    font-weight: bold;
    color: #667eea;
    margin-bottom: 15px;
}}

#algorithmSteps {{
    counter-reset: step-counter;
}}

#algorithmSteps .step {{
    counter-increment: step-counter;
    padding: 10px;
    margin: 10px 0;
    background: {bg_color};
    border-left: 4px solid #667eea;
    border-radius: 5px;
}}

#algorithmSteps .step::before {{
    content: counter(step-counter) ". ";
    font-weight: bold;
    color: #667eea;
}}

canvas {{
    max-height: 300px;
}}

#complexityDetails {{
    margin-top: 20px;
}}

.complexity-metric {{
    display: flex;
    justify-content: space-between;
    padding: 10px;
    margin: 5px 0;
    background: {bg_color};
    border-radius: 5px;
}}

#logicInterpretation {{
    font-size: 1.1em;
    line-height: 1.8;
    padding: 15px;
    background: {bg_color};
    border-radius: 5px;
    margin-bottom: 15px;
}}

.match-indicator {{
    padding: 15px;
    border-radius: 5px;
    font-weight: bold;
    text-align: center;
}}

.match-indicator.match {{
    background: #d4edda;
    color: #155724;
    border: 1px solid #c3e6cb;
}}

.match-indicator.mismatch {{
    background: #f8d7da;
    color: #721c24;
    border: 1px solid #f5c6cb;
}}

#userGoal {{
    width: 100%;
    min-height: 100px;
    padding: 10px;
    border: 1px solid {border_color};
    border-radius: 5px;
    font-family: inherit;
    font-size: 1em;
    margin-bottom: 10px;
    resize: vertical;
}}

.btn-rethink {{
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border: none;
    padding: 12px 30px;
    font-size: 1.1em;
    border-radius: 5px;
    cursor: pointer;
    transition: transform 0.2s;
}}

.btn-rethink:hover {{
    transform: scale(1.05);
}}

.btn-rethink:disabled {{
    opacity: 0.5;
    cursor: not-allowed;
}}

.process-timeline {{
    display: flex;
    justify-content: space-between;
    margin-bottom: 20px;
}}

.timeline-step {{
    flex: 1;
    text-align: center;
    padding: 10px;
    background: {bg_color};
    margin: 0 5px;
    border-radius: 5px;
    border-left: 4px solid #667eea;
}}

.timeline-step.active {{
    background: #667eea;
    color: white;
}}

.candidates-comparison {{
    margin-top: 20px;
}}

.candidate-card {{
    padding: 15px;
    margin: 10px 0;
    background: {bg_color};
    border-radius: 5px;
    border-left: 4px solid #999;
}}

.candidate-card.winner {{
    border-left-color: #28a745;
    background: linear-gradient(90deg, rgba(40,167,69,0.1) 0%, {bg_color} 100%);
}}

.candidate-header {{
    display: flex;
    justify-content: space-between;
    margin-bottom: 10px;
    font-weight: bold;
}}

.score-breakdown {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-top: 10px;
}}

.score-item {{
    text-align: center;
    padding: 8px;
    background: white;
    border-radius: 5px;
    border: 1px solid {border_color};
}}

.score-label {{
    font-size: 0.9em;
    color: #666;
}}

.score-value {{
    font-size: 1.2em;
    font-weight: bold;
    color: #667eea;
}}

pre[class*="language-"] {{
    margin: 10px 0;
    border-radius: 5px;
}}

.diff-controls {{
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 15px;
    flex-wrap: wrap;
}}

.diff-controls select {{
    padding: 6px 10px;
    border: 1px solid {border_color};
    border-radius: 5px;
    font-size: 1em;
    background: {panel_bg};
    color: {text_color};
}}

.btn-diff {{
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border: none;
    padding: 8px 20px;
    font-size: 1em;
    border-radius: 5px;
    cursor: pointer;
}}

.btn-diff:hover {{ opacity: 0.9; }}

#diffOutput {{
    font-family: 'Courier New', monospace;
    font-size: 0.85em;
    line-height: 1.5;
    overflow-x: auto;
}}

.diff-line {{
    display: block;
    padding: 2px 8px;
    white-space: pre;
}}

.diff-added {{
    background: rgba(40, 167, 69, 0.15);
    color: #28a745;
    border-left: 3px solid #28a745;
}}

.diff-removed {{
    background: rgba(220, 53, 69, 0.15);
    color: #dc3545;
    border-left: 3px solid #dc3545;
}}

.diff-context {{
    color: {text_color};
    opacity: 0.7;
    border-left: 3px solid transparent;
}}

.diff-header {{
    background: rgba(102, 126, 234, 0.15);
    color: #667eea;
    font-weight: bold;
    padding: 4px 8px;
    margin: 8px 0 4px;
    border-radius: 3px;
}}

.diff-stats {{
    display: flex;
    gap: 15px;
    margin-bottom: 10px;
    font-size: 0.9em;
}}

.diff-stat-added {{ color: #28a745; font-weight: bold; }}
.diff-stat-removed {{ color: #dc3545; font-weight: bold; }}

@media (max-width: 1200px) {{
    .dashboard-grid {{
        grid-template-columns: 1fr;
    }}
    
    .panel-winner {{
        grid-column: span 1;
    }}
    
    .panel-diff {{
        grid-column: span 1;
    }}
}}
"""
        
        with open(css_path, 'w', encoding='utf-8') as f:
            f.write(css_content)
    
    def _generate_js(self, output_dir: str):
        """Generate JavaScript file - will continue in next message due to length."""
        js_path = os.path.join(output_dir, 'dashboard.js')
        
        # JavaScript content with error handling
        js_content = """// Dashboard JavaScript - Interactive functionality
let dashboardData = null;

function initDashboard(data) {
    try {
        console.log('Initializing dashboard with data:', data);
        dashboardData = data;
        
        // Initialize all panels with error handling
        try { initWinnerPanel(); } catch(e) { console.error('Winner panel error:', e); }
        try { initAlgorithmPanel(); } catch(e) { console.error('Algorithm panel error:', e); }
        try { initComplexityPanel(); } catch(e) { console.error('Complexity panel error:', e); }
        try { initLogicPanel(); } catch(e) { console.error('Logic panel error:', e); }
        try { initRethinkPanel(); } catch(e) { console.error('Rethink panel error:', e); }
        try { initProcessPanel(); } catch(e) { console.error('Process panel error:', e); }
        
        // Initialize panel controls
        try { initPanelControls(); } catch(e) { console.error('Panel controls error:', e); }
        try { initDiffPanel(); } catch(e) { console.error('Diff panel error:', e); }
        
        console.log('Dashboard initialized successfully');
    } catch(e) {
        console.error('Dashboard initialization failed:', e);
    }
}

function initWinnerPanel() {
    console.log('Initializing winner panel...');
    const winner = dashboardData.candidates[dashboardData.winner.index];
    const winnerInfo = document.getElementById('winnerInfo');
    
    if (!winnerInfo) {
        console.error('winnerInfo element not found');
        return;
    }
    
    winnerInfo.innerHTML = `
        <div class="winner-details">
            <p><strong>Strategy:</strong> ${winner.strategy}</p>
            <p><strong>Total Score:</strong> ${winner.scores.total.toFixed(3)}</p>
            <div class="score-breakdown">
                <div class="score-item">
                    <div class="score-label">Semantic</div>
                    <div class="score-value">${winner.scores.semantic.toFixed(2)}</div>
                </div>
                <div class="score-item">
                    <div class="score-label">Complexity</div>
                    <div class="score-value">${winner.scores.complexity.toFixed(2)}</div>
                </div>
                <div class="score-item">
                    <div class="score-label">Logic</div>
                    <div class="score-value">${winner.scores.logic.toFixed(2)}</div>
                </div>
                <div class="score-item">
                    <div class="score-label">Tests</div>
                    <div class="score-value">${winner.scores.test.toFixed(2)}</div>
                </div>
            </div>
        </div>
    `;
    console.log('Winner panel initialized');
}

function initAlgorithmPanel() {
    console.log('Initializing algorithm panel...');
    const winner = dashboardData.candidates[dashboardData.winner.index];
    const algorithm = winner.analysis.algorithm || {};
    const steps = algorithm.steps || [];
    
    const stepsContainer = document.getElementById('algorithmSteps');
    if (!stepsContainer) {
        console.error('algorithmSteps element not found');
        return;
    }
    
    if (steps.length === 0) {
        stepsContainer.innerHTML = '<div class="step">No algorithm steps available</div>';
    } else {
        stepsContainer.innerHTML = steps.map((step, index) => 
            `<div class="step">${index + 1}. ${step}</div>`
        ).join('');
    }
    console.log('Algorithm panel initialized with', steps.length, 'steps');
}

function initComplexityPanel() {
    console.log('Initializing complexity panel...');

    const ctx = document.getElementById('complexityChart');
    if (ctx) {
        const datasets = [];
        const colors = [
            { border: '#667eea', bg: 'rgba(102, 126, 234, 0.1)' },
            { border: '#f093fb', bg: 'rgba(240, 147, 251, 0.1)' },
            { border: '#4facfe', bg: 'rgba(79, 172, 254, 0.1)' }
        ];

        let inputSizes = [];
        let chartTitle = 'Estimated Execution Time vs Input Size (cc-scaled)';

        dashboardData.candidates.forEach((candidate, index) => {
            const complexity = candidate.analysis.complexity || {};
            if (!complexity.complexity_by_input) return;
            const entries = Object.entries(complexity.complexity_by_input);
            if (!entries.length) return;

            inputSizes = entries.map(e => e[0]);
            const times = entries.map(e => parseFloat(e[1]));
            const isMeasured = complexity.timing_source === 'measured';

            const color = colors[index % colors.length];
            const isWinner = candidate.is_winner;
            const cc = complexity.cyclomatic_complexity || 1;

            // If measured: use real times directly.
            // If estimated: scale by cyclomatic complexity so lines differ visually.
            const plotData = isMeasured
                ? times
                : times.map(t => parseFloat((t * (cc / 10)).toFixed(6)));

            datasets.push({
                label: `${candidate.strategy}${isWinner ? ' ★' : ''} — ${complexity.time_complexity || 'O(?)'} (cc=${cc})`,
                data: plotData,
                borderColor: color.border,
                backgroundColor: color.bg,
                borderWidth: isWinner ? 3 : 2,
                tension: 0.4,
                pointRadius: isWinner ? 5 : 3
            });
            if (isMeasured) chartTitle = 'Measured Execution Time vs Input Size (ms)';
        });

        if (datasets.length > 0) {
            try {
                new Chart(ctx, {
                    type: 'line',
                    data: { labels: inputSizes, datasets },
                    options: {
                        responsive: true,
                        plugins: {
                            title: { display: true, text: chartTitle },
                            legend: { display: true, position: 'bottom' },
                            tooltip: {
                                callbacks: {
                                    label: c => `${c.dataset.label}: ${c.parsed.y.toFixed(4)} ms`
                                }
                            }
                        },
                        scales: {
                            y: {
                                beginAtZero: true,
                                title: { display: true, text: 'Execution Time (ms, cc-scaled)' },
                                ticks: { callback: v => v < 0.001 ? v.toExponential(1) : v.toFixed(3) }
                            },
                            x: { title: { display: true, text: 'Input Size (n)' } }
                        }
                    }
                });
                console.log('Complexity chart created with', datasets.length, 'candidates');
            } catch(e) { console.error('Chart creation failed:', e); }
        } else {
            console.warn('No complexity data available for any candidate');
        }
    } else {
        console.error('Chart context not found');
    }

    // Display complexity details for winner
    const winner = dashboardData.candidates[dashboardData.winner.index];
    const complexity = winner.analysis.complexity || {};
    
    const detailsContainer = document.getElementById('complexityDetails');
    if (!detailsContainer) {
        console.error('complexityDetails element not found');
        return;
    }
    
    detailsContainer.innerHTML = `
        <h4>Winner Complexity Details:</h4>
        <div class="complexity-metric">
            <span>Time Complexity:</span>
            <strong>${complexity.time_complexity || 'N/A'}</strong>
        </div>
        <div class="complexity-metric">
            <span>Space Complexity:</span>
            <strong>${complexity.space_complexity || 'N/A'}</strong>
        </div>
        <div class="complexity-metric">
            <span>Cyclomatic Complexity:</span>
            <strong>${complexity.cyclomatic_complexity || 'N/A'}</strong>
        </div>
    `;
    console.log('Complexity panel initialized');
}

function initLogicPanel() {
    console.log('Initializing logic panel...');
    const winner = dashboardData.candidates[dashboardData.winner.index];
    const logic = winner.analysis.logic || {};
    
    const interpretation = logic.interpretation || 'No interpretation available';
    const confidence = logic.confidence || 0.5;
    
    const logicElem = document.getElementById('logicInterpretation');
    if (!logicElem) {
        console.error('logicInterpretation element not found');
        return;
    }
    
    logicElem.textContent = interpretation;
    
    const matchIndicator = document.getElementById('matchIndicator');
    if (!matchIndicator) {
        console.error('matchIndicator element not found');
        return;
    }
    
    if (confidence >= 0.7) {
        matchIndicator.className = 'match-indicator match';
        matchIndicator.textContent = '✓ High Confidence - Logic interpretation matches expected behavior';
    } else {
        matchIndicator.className = 'match-indicator mismatch';
        matchIndicator.textContent = '⚠ Low Confidence - Consider using Rethink feature';
    }
    console.log('Logic panel initialized with confidence:', confidence);
}

function initRethinkPanel() {
    console.log('Initializing rethink panel...');
    const rethinkButton = document.getElementById('rethinkButton');
    const userGoal = document.getElementById('userGoal');
    const rethinkStatus = document.getElementById('rethinkStatus');

    if (!rethinkButton || !userGoal || !rethinkStatus) {
        console.error('Rethink panel elements not found');
        return;
    }

    if (!dashboardData.config.enable_rethink) {
        rethinkButton.disabled = true;
        rethinkStatus.textContent = 'Rethink feature is disabled';
        return;
    }

    rethinkButton.addEventListener('click', async () => {
        const goal = userGoal.value.trim();
        if (!goal) {
            rethinkStatus.innerHTML = '<span style="color:red">Please describe your goal first.</span>';
            return;
        }

        rethinkButton.disabled = true;
        rethinkStatus.innerHTML = '<span style="color:#667eea">⏳ Sending rethink request to healing agent...</span>';

        // Build a payload the backend can use
        const payload = {
            goal: goal,
            winner_code: dashboardData.candidates[dashboardData.winner.index].code,
            function_name: dashboardData.metadata.function_name,
            error_type: dashboardData.metadata.error_type,
            error_message: dashboardData.metadata.error_message
        };

        try {
            // Try to POST to a local rethink endpoint (healing agent must be running)
            const resp = await fetch('http://localhost:7331/rethink', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
                signal: AbortSignal.timeout(60000)
            });

            if (resp.ok) {
                const data = await resp.json();
                rethinkStatus.innerHTML = `
                    <div style="margin-top:12px;padding:12px;background:#d4edda;border-radius:6px;border:1px solid #c3e6cb">
                        <strong style="color:#155724">✓ Rethink complete!</strong>
                        <p style="margin:8px 0 4px;color:#155724">${data.summary || 'New candidate generated.'}</p>
                        <details style="margin-top:8px">
                            <summary style="cursor:pointer;color:#155724;font-weight:bold">View new code</summary>
                            <pre style="margin-top:8px;padding:10px;background:#f8f9fa;border-radius:4px;overflow-x:auto;font-size:0.8em">${escapeHtml(data.code || '')}</pre>
                        </details>
                    </div>`;
            } else {
                throw new Error(`Server returned ${resp.status}`);
            }
        } catch (err) {
            // Server not running — show a clean actionable prompt
            const escapedGoal = escapeHtml(goal);
            const escapedFn   = escapeHtml(dashboardData.metadata.function_name);
            rethinkStatus.innerHTML = `
                <div style="margin-top:12px;padding:12px;background:#fff3cd;border-radius:6px;border:1px solid #ffc107">
                    <strong style="color:#856404">💡 Rethink prompt ready</strong>
                    <p style="color:#856404;margin:6px 0 8px">
                        The healing agent server is not running. To use rethink, start it with:<br>
                        <code style="background:#f8f9fa;padding:2px 6px;border-radius:3px">python -m healing_agent.server</code>
                    </p>
                    <p style="color:#856404;margin:0 0 6px">Or copy this goal and re-run the example with it as a comment in your code:</p>
                    <textarea readonly style="width:100%;height:60px;font-size:0.85em;padding:8px;border-radius:4px;border:1px solid #ffc107;background:#fffdf0;resize:vertical">${escapedGoal}</textarea>
                    <p style="color:#6c757d;font-size:0.8em;margin:6px 0 0">Function: <strong>${escapedFn}</strong> | Error: ${escapeHtml(dashboardData.metadata.error_type)}</p>
                </div>`;
        }

        rethinkButton.disabled = false;
    });
    console.log('Rethink panel initialized');
}

function escapeHtml(str) {
    return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function initProcessPanel() {
    console.log('Initializing process panel...');
    const timeline = document.getElementById('processTimeline');
    if (!timeline) {
        console.error('processTimeline element not found');
        return;
    }

    timeline.innerHTML = `
        <div class="timeline-step active">Generation</div>
        <div class="timeline-step active">Execution</div>
        <div class="timeline-step active">Scoring</div>
        <div class="timeline-step active">Selection</div>
    `;
    
    const comparison = document.getElementById('candidatesComparison');
    if (!comparison) {
        console.error('candidatesComparison element not found');
        return;
    }
    
    comparison.innerHTML = dashboardData.candidates.map(candidate => `
        <div class="candidate-card ${candidate.is_winner ? 'winner' : ''}">
            <div class="candidate-header">
                <span>${candidate.strategy} ${candidate.is_winner ? '🏆' : ''}</span>
                <span>Score: ${candidate.scores.total.toFixed(3)}</span>
            </div>
            <div class="score-breakdown">
                <div class="score-item">
                    <div class="score-label">Semantic</div>
                    <div class="score-value">${candidate.scores.semantic.toFixed(2)}</div>
                </div>
                <div class="score-item">
                    <div class="score-label">Complexity</div>
                    <div class="score-value">${candidate.scores.complexity.toFixed(2)}</div>
                </div>
                <div class="score-item">
                    <div class="score-label">Logic</div>
                    <div class="score-value">${candidate.scores.logic.toFixed(2)}</div>
                </div>
                <div class="score-item">
                    <div class="score-label">Tests</div>
                    <div class="score-value">${candidate.scores.test.toFixed(2)}</div>
                </div>
            </div>
        </div>
    `).join('');
    console.log('Process panel initialized with', dashboardData.candidates.length, 'candidates');
}

function initPanelControls() {
    console.log('Initializing panel controls...');
    // Panel collapse/expand
    document.querySelectorAll('.panel-toggle').forEach(button => {
        button.addEventListener('click', (e) => {
            e.stopPropagation();
            const panel = button.closest('.panel');
            const content = panel.querySelector('.panel-content');
            
            if (content.style.display === 'none') {
                content.style.display = 'block';
                button.textContent = '−';
            } else {
                content.style.display = 'none';
                button.textContent = '+';
            }
        });
    });
    
    // Make panels draggable (basic implementation)
    if (dashboardData.config.draggable) {
        document.querySelectorAll('.panel-header').forEach(header => {
            header.style.cursor = 'move';
            // Full drag implementation would require additional library
        });
    }
    console.log('Panel controls initialized');
}

function initDiffPanel() {
    const sel = document.getElementById('diffCandidateSelect');
    const out = document.getElementById('diffOutput');
    const controls = document.querySelector('.diff-controls');
    if (!sel || !out) return;

    const original = dashboardData.original_code || '';
    if (!original) {
        out.innerHTML = '<p style="color:orange">Original code not available.</p>';
        return;
    }

    // Populate dropdown
    dashboardData.candidates.forEach((c, i) => {
        const opt = document.createElement('option');
        opt.value = i;
        opt.textContent = `Candidate ${i}: ${c.strategy}${c.is_winner ? ' ★ Winner' : ''}`;
        sel.appendChild(opt);
    });

    function showDiff() {
        const idx = parseInt(sel.value);
        const candidate = dashboardData.candidates[idx];
        out.innerHTML = computeDiff(original, candidate.code, 'original', candidate.strategy);
    }

    sel.addEventListener('change', showDiff);
    // Show winner by default
    sel.value = dashboardData.winner.index;
    showDiff();
}

function computeDiff(codeA, codeB, labelA, labelB) {
    const linesA = codeA.split('\\n');
    const linesB = codeB.split('\\n');

    const capM = Math.min(linesA.length, 400), capN = Math.min(linesB.length, 400);
    const dp = Array.from({length: capM + 1}, () => new Array(capN + 1).fill(0));
    for (let i = 1; i <= capM; i++)
        for (let j = 1; j <= capN; j++)
            dp[i][j] = linesA[i-1] === linesB[j-1] ? dp[i-1][j-1] + 1 : Math.max(dp[i-1][j], dp[i][j-1]);

    const ops = [];
    let i = capM, j = capN;
    while (i > 0 || j > 0) {
        if (i > 0 && j > 0 && linesA[i-1] === linesB[j-1]) {
            ops.unshift({type: 'ctx', line: linesA[i-1]}); i--; j--;
        } else if (j > 0 && (i === 0 || dp[i][j-1] >= dp[i-1][j])) {
            ops.unshift({type: 'add', line: linesB[j-1]}); j--;
        } else {
            ops.unshift({type: 'rem', line: linesA[i-1]}); i--;
        }
    }

    const added   = ops.filter(o => o.type === 'add').length;
    const removed = ops.filter(o => o.type === 'rem').length;

    if (added === 0 && removed === 0)
        return '<p style="color:#28a745;font-weight:bold;padding:6px">✓ Identical to original</p>';

    const CONTEXT = 3;
    const changed = new Set(ops.map((o, idx) => o.type !== 'ctx' ? idx : -1).filter(x => x >= 0));
    const visible = new Set();
    changed.forEach(idx => {
        for (let k = Math.max(0, idx - CONTEXT); k <= Math.min(ops.length - 1, idx + CONTEXT); k++)
            visible.add(k);
    });

    let html = `<div class="diff-stats">
        <span class="diff-stat-added">+${added} lines added</span>
        <span class="diff-stat-removed">-${removed} lines removed</span>
    </div>`;

    let lastVisible = -2;
    ops.forEach((op, idx) => {
        if (!visible.has(idx)) return;
        if (idx > lastVisible + 1) html += `<div class="diff-header">@@ ... @@</div>`;
        lastVisible = idx;
        const escaped = op.line.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
        const prefix = op.type === 'add' ? '+' : op.type === 'rem' ? '-' : ' ';
        const cls    = op.type === 'add' ? 'diff-added' : op.type === 'rem' ? 'diff-removed' : 'diff-context';
        html += `<span class="diff-line ${cls}">${prefix} ${escaped}</span>`;
    });
    return html;
}
"""
        
        with open(js_path, 'w', encoding='utf-8') as f:
            f.write(js_content)
    
    def _open_in_browser(self, html_path: str):
        """Open dashboard in default browser."""
        try:
            # Convert to absolute path and use file:// URL
            abs_path = os.path.abspath(html_path)
            file_url = f"file:///{abs_path.replace(os.sep, '/')}"
            webbrowser.open(file_url)
            
            if self.debug:
                print(f"♣ Opening dashboard in browser: {file_url}")
        except Exception as e:
            if self.debug:
                print(f"♣ Error opening browser: {e}")
