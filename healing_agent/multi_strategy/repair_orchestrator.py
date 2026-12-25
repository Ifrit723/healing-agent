"""
Repair Orchestrator - Coordinates the multi-strategy repair workflow.
"""

from typing import Dict, Any, Optional
import time


class RepairOrchestrator:
    """
    Coordinates the entire multi-strategy repair workflow.
    
    This class orchestrates patch generation, isolation execution, scoring,
    and tournament selection to find the best fix for a given error.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the repair orchestrator with configuration.
        
        Args:
            config: Configuration dictionary from healing_agent_config.py
        """
        self.config = config
        self.multi_strategy_config = config.get('MULTI_STRATEGY_CONFIG', {})
        self.debug = config.get('DEBUG', False)
        
        # Validate configuration
        self._validate_config()
        
    def _validate_config(self) -> None:
        """
        Validate configuration values and apply defaults.
        
        Logs warnings for invalid values and uses defaults.
        """
        defaults = {
            'num_candidates': 5,
            'generation_timeout': 30.0,
            'execution_timeout': 10.0,
            'scoring_weights': {
                'test_passage': 0.4,
                'exception_freedom': 0.3,
                'code_similarity': 0.2,
                'complexity': 0.1
            },
            'tie_breaker': 'similarity',
            'complexity_penalty_rate': 0.1,
            'strategies': {
                'conservative': {
                    'temperature': 0.2,
                    'prompt_suffix': 'Make minimal changes to fix the error.'
                },
                'creative': {
                    'temperature': 0.9,
                    'prompt_suffix': 'Consider alternative approaches to solve this error.'
                },
                'focused': {
                    'temperature': 0.5,
                    'prompt_suffix': 'Focus on the specific error context provided.'
                }
            }
        }
        
        # Validate num_candidates
        num_candidates = self.multi_strategy_config.get('num_candidates', defaults['num_candidates'])
        if not isinstance(num_candidates, int) or num_candidates < 1:
            print(f"♣ Warning: Invalid num_candidates ({num_candidates}), using default: {defaults['num_candidates']}")
            self.multi_strategy_config['num_candidates'] = defaults['num_candidates']
        
        # Validate generation_timeout
        gen_timeout = self.multi_strategy_config.get('generation_timeout', defaults['generation_timeout'])
        if not isinstance(gen_timeout, (int, float)) or gen_timeout <= 0:
            print(f"♣ Warning: Invalid generation_timeout ({gen_timeout}), using default: {defaults['generation_timeout']}")
            self.multi_strategy_config['generation_timeout'] = defaults['generation_timeout']
        
        # Validate execution_timeout
        exec_timeout = self.multi_strategy_config.get('execution_timeout', defaults['execution_timeout'])
        if not isinstance(exec_timeout, (int, float)) or exec_timeout <= 0:
            print(f"♣ Warning: Invalid execution_timeout ({exec_timeout}), using default: {defaults['execution_timeout']}")
            self.multi_strategy_config['execution_timeout'] = defaults['execution_timeout']
        
        # Validate scoring_weights
        weights = self.multi_strategy_config.get('scoring_weights', defaults['scoring_weights'])
        if not isinstance(weights, dict) or not all(isinstance(v, (int, float)) and v >= 0 for v in weights.values()):
            print(f"♣ Warning: Invalid scoring_weights, using defaults")
            self.multi_strategy_config['scoring_weights'] = defaults['scoring_weights']
        
        # Validate tie_breaker
        tie_breaker = self.multi_strategy_config.get('tie_breaker', defaults['tie_breaker'])
        if tie_breaker not in ['similarity', 'complexity', 'generation_order']:
            print(f"♣ Warning: Invalid tie_breaker ({tie_breaker}), using default: {defaults['tie_breaker']}")
            self.multi_strategy_config['tie_breaker'] = defaults['tie_breaker']
        
        # Validate complexity_penalty_rate
        penalty_rate = self.multi_strategy_config.get('complexity_penalty_rate', defaults['complexity_penalty_rate'])
        if not isinstance(penalty_rate, (int, float)) or penalty_rate < 0:
            print(f"♣ Warning: Invalid complexity_penalty_rate ({penalty_rate}), using default: {defaults['complexity_penalty_rate']}")
            self.multi_strategy_config['complexity_penalty_rate'] = defaults['complexity_penalty_rate']
        
        # Validate strategies
        strategies = self.multi_strategy_config.get('strategies', defaults['strategies'])
        if not isinstance(strategies, dict) or len(strategies) < 1:
            print(f"♣ Warning: Invalid strategies configuration, using defaults")
            self.multi_strategy_config['strategies'] = defaults['strategies']
    
    def repair(self, context: Dict[str, Any]) -> Optional[str]:
        """
        Execute multi-strategy repair workflow.
        
        Args:
            context: Exception context from exception_handler
            
        Returns:
            Fixed code string or None if all candidates fail
        """
        start_time = time.time()
        metrics = {
            'total_time': 0.0,
            'generation_time': 0.0,
            'execution_time': 0.0,
            'scoring_time': 0.0,
            'selection_time': 0.0,
            'per_candidate_times': {}
        }
        
        try:
            if self.debug:
                print(f"♣ Starting multi-strategy repair with {self.multi_strategy_config['num_candidates']} candidates")
            
            # Phase 1: Generate candidates
            gen_start = time.time()
            try:
                from .patch_generator import PatchGenerator
                from ..ai_broker import get_ai_response
                
                generator = PatchGenerator(self.config, get_ai_response)
                candidates = generator.generate_candidates(
                    context,
                    self.multi_strategy_config['num_candidates'],
                    self.multi_strategy_config['generation_timeout']
                )
                metrics['generation_time'] = time.time() - gen_start
                
                if not candidates:
                    print("♣ No candidates generated, falling back to single-patch mode")
                    return None
                
                if self.debug:
                    print(f"♣ Generated {len(candidates)} candidates in {metrics['generation_time']:.2f}s")
                    
            except ImportError:
                if self.debug:
                    print("♣ PatchGenerator not yet implemented, falling back to single-patch mode")
                return None
            
            # Phase 2: Execute candidates in isolation
            exec_start = time.time()
            try:
                from .isolation_executor import IsolationExecutor
                
                executor = IsolationExecutor(self.config)
                execution_results = []
                
                for candidate in candidates:
                    result = executor.execute_candidate(
                        candidate,
                        context,
                        self.multi_strategy_config['execution_timeout']
                    )
                    execution_results.append(result)
                    metrics['per_candidate_times'][f"exec_{candidate.strategy.name}"] = result.execution_time
                
                executor.cleanup()
                metrics['execution_time'] = time.time() - exec_start
                
                candidates, execution_results = self._drop_failed_candidates(
                    candidates, execution_results
                )
                
                if self.debug:
                    print(f"♣ Executed {len(execution_results)} candidates in {metrics['execution_time']:.2f}s")
                    
            except ImportError:
                if self.debug:
                    print("♣ IsolationExecutor not yet implemented, falling back to single-patch mode")
                return None
            
            # Phase 3: Score candidates with enhanced 4-layer analysis
            score_start = time.time()
            try:
                from .scoring_engine import ScoringEngine
                
                # Initialize scoring engine
                engine = ScoringEngine(self.config)
                
                # Initialize analyzers for enhanced scoring
                analysis_results = self._initialize_analyzers_and_analyze(
                    engine, candidates, context
                )
                
                scores = []
                original_function = context.get('function_info', {}).get('source_code', '')
                original_exception = context.get('error', {}).get('type', '')
                
                for candidate, exec_result in zip(candidates, execution_results):
                    score = engine.score_candidate(
                        candidate,
                        exec_result,
                        original_function,
                        original_exception,
                        context  # Pass context for logic interpretation
                    )
                    scores.append(score)
                
                metrics['scoring_time'] = time.time() - score_start
                
                if self.debug:
                    print(f"♣ Scored {len(scores)} candidates in {metrics['scoring_time']:.2f}s")
                    for i, (candidate, score) in enumerate(zip(candidates, scores)):
                        print(f"  • Candidate {i} ({candidate.strategy.name}): {score.total_score:.3f}")
                        
            except ImportError:
                if self.debug:
                    print("♣ ScoringEngine not yet implemented, falling back to single-patch mode")
                return None
            
            # Phase 4: Select best candidate via tournament
            select_start = time.time()
            try:
                from .tournament_selector import TournamentSelector
                
                selector = TournamentSelector(self.config)
                winner, winner_score, match_history = selector.select_best(candidates, scores)
                
                metrics['selection_time'] = time.time() - select_start
                
                if self.debug:
                    print(f"♣ Selected winner in {metrics['selection_time']:.2f}s")
                    print(f"♣ Winner: {winner.strategy.name} with score {winner_score.total_score:.3f}")
                
                # Check if winner has acceptable exception freedom score
                if winner_score.exception_score == 0.0:
                    print("♣ Warning: Winner still throws the same exception, not applying fix")
                    return None
                
                # Phase 5: Log performance metrics
                metrics['total_time'] = time.time() - start_time
                self._log_performance_metrics(metrics)
                
                # Save candidates and results if enabled
                if self.config.get('SAVE_AI_FIXES', True):
                    self._save_candidates_and_results(
                        context, candidates, scores, winner, winner_score, match_history, metrics
                    )
                
                # Phase 6: Generate Enhanced Interactive Dashboard
                self._generate_dashboard(
                    context, candidates, scores, winner, winner_score, analysis_results
                )
                
                return winner.code
                
            except ImportError:
                if self.debug:
                    print("♣ TournamentSelector not yet implemented, falling back to single-patch mode")
                return None
                
        except Exception as e:
            print(f"♣ Error in multi-strategy repair: {str(e)}")
            if self.debug:
                import traceback
                traceback.print_exc()
            return None
    
    def _drop_failed_candidates(self, candidates: list, execution_results: list):
        """
        Keep only the candidates that ran without an exception.
        
        The score does not include the execution result, so without this step a
        candidate that still crashes could beat one that works. If every candidate
        failed, all are kept: the isolated run lacks the module's own imports and
        passes arguments as JSON, so it can fail even when the fix is good.
        """
        passed = [
            (candidate, result)
            for candidate, result in zip(candidates, execution_results)
            if result.success
        ]
        if not passed:
            print("♣ Warning: No candidate ran cleanly in isolation, the fix is unverified")
            return candidates, execution_results
        return [c for c, _ in passed], [r for _, r in passed]
    
    def _log_performance_metrics(self, metrics: Dict[str, float]) -> None:
        """
        Log timing and performance data.
        
        Args:
            metrics: Dictionary of performance metrics
        """
        if self.debug:
            print(f"♣ Performance Metrics:")
            print(f"  • Total time: {metrics.get('total_time', 0):.2f}s")
            print(f"  • Generation time: {metrics.get('generation_time', 0):.2f}s")
            print(f"  • Execution time: {metrics.get('execution_time', 0):.2f}s")
            print(f"  • Scoring time: {metrics.get('scoring_time', 0):.2f}s")
            print(f"  • Selection time: {metrics.get('selection_time', 0):.2f}s")
    
    def _save_candidates_and_results(
        self,
        context: Dict[str, Any],
        candidates: list,
        scores: list,
        winner,
        winner_score,
        match_history: list,
        metrics: Dict[str, float]
    ) -> None:
        """
        Save all candidates, scores, tournament results, and metrics to files.
        
        Args:
            context: Original exception context
            candidates: List of all candidates
            scores: List of all scores
            winner: Winning candidate
            winner_score: Winner's score
            match_history: Tournament match history
            metrics: Performance metrics
        """
        import os
        import json
        import datetime
        
        # Create directory for this repair session
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        function_name = context.get('function_info', {}).get('name', 'unknown')
        session_dir = f"_healing_agent_fixes/{timestamp}_{function_name}_candidates"
        
        try:
            os.makedirs(session_dir, exist_ok=True)
            
            # Save each candidate
            for i, candidate in enumerate(candidates):
                candidate_file = os.path.join(session_dir, f"candidate_{i}_{candidate.strategy.name}.py")
                with open(candidate_file, 'w', encoding='utf-8') as f:
                    f.write(candidate.code)
            
            # Save scores
            scores_data = []
            for i, (candidate, score) in enumerate(zip(candidates, scores)):
                score_entry = {
                    'candidate_id': i,
                    'strategy': candidate.strategy.name,
                    'test_score': score.test_score,
                    'exception_score': score.exception_score,
                    'similarity_score': score.similarity_score,
                    'complexity_score': score.complexity_score,
                    'total_score': score.total_score,
                    'weights': score.criterion_weights
                }
                scores_data.append(score_entry)
            
            scores_file = os.path.join(session_dir, 'scores.json')
            with open(scores_file, 'w', encoding='utf-8') as f:
                json.dump(scores_data, f, indent=2)
            
            # Save tournament results
            tournament_data = {
                'matches': [
                    {
                        'candidate_a': candidates.index(match.candidate_a),
                        'candidate_b': candidates.index(match.candidate_b),
                        'score_a': match.score_a.total_score,
                        'score_b': match.score_b.total_score,
                        'winner': candidates.index(match.winner),
                        'reason': match.reason
                    }
                    for match in match_history
                ],
                'winner': {
                    'candidate_id': candidates.index(winner),
                    'strategy': winner.strategy.name,
                    'total_score': winner_score.total_score
                }
            }
            
            tournament_file = os.path.join(session_dir, 'tournament.json')
            with open(tournament_file, 'w', encoding='utf-8') as f:
                json.dump(tournament_data, f, indent=2)
            
            # Save winner
            winner_file = os.path.join(session_dir, 'winner.py')
            with open(winner_file, 'w', encoding='utf-8') as f:
                f.write(winner.code)
            
            # Save metrics
            metrics_file = os.path.join(session_dir, 'metrics.json')
            with open(metrics_file, 'w', encoding='utf-8') as f:
                json.dump(metrics, f, indent=2)
            
            if self.debug:
                print(f"♣ Saved all candidates and results to: {session_dir}")
                
        except Exception as e:
            print(f"♣ Warning: Failed to save candidates and results: {str(e)}")
    
    def _initialize_analyzers_and_analyze(
        self,
        engine,
        candidates: list,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Initialize all analyzers and perform comprehensive analysis.
        
        Args:
            engine: ScoringEngine instance
            candidates: List of candidate patches
            context: Exception context
            
        Returns:
            Dictionary with all analysis results
        """
        analysis_results = {
            'semantic_analysis': {},
            'complexity_analysis': {},
            'logic_interpretation': {},
            'algorithm': {}
        }
        
        try:
            # Import analyzers
            from ..dashboard import (
                SemanticAnalyzer,
                ComplexityAnalyzer,
                LogicInterpreter,
                AlgorithmGenerator
            )
            from ..ai_broker import get_ai_response
            
            # Initialize analyzers
            semantic_analyzer = SemanticAnalyzer(self.config)
            complexity_analyzer = ComplexityAnalyzer(self.config)
            logic_interpreter = LogicInterpreter(self.config, get_ai_response)
            algorithm_generator = AlgorithmGenerator(self.config, get_ai_response)
            
            # Set analyzers in scoring engine
            engine.set_analyzers(semantic_analyzer, complexity_analyzer, logic_interpreter)
            
            # Analyze each candidate
            function_name = context.get('function_info', {}).get('name', 'unknown')
            
            for i, candidate in enumerate(candidates):
                if self.debug:
                    print(f"♣ Analyzing candidate {i} ({candidate.strategy.name})...")
                
                # Semantic analysis
                try:
                    semantic_result = semantic_analyzer.analyze(candidate.code, function_name)
                    analysis_results['semantic_analysis'][i] = semantic_result
                except Exception as e:
                    if self.debug:
                        print(f"♣ Semantic analysis error for candidate {i}: {e}")
                    analysis_results['semantic_analysis'][i] = {'score': 0.5, 'issues': [str(e)]}
                
                # Complexity analysis + time estimates from the Big-O class
                try:
                    complexity_result = complexity_analyzer.analyze(candidate.code, function_name)
                    # The call arguments are not passed on, so this uses the formula
                    real_times = complexity_analyzer.benchmark_execution_time(
                        candidate.code, function_name, context
                    )
                    complexity_result['complexity_by_input'] = real_times
                    complexity_result['timing_source'] = 'estimated'
                    analysis_results['complexity_analysis'][i] = complexity_result
                except Exception as e:
                    if self.debug:
                        print(f"♣ Complexity analysis error for candidate {i}: {e}")
                    analysis_results['complexity_analysis'][i] = {'score': 0.5}
                
                # Logic interpretation
                try:
                    logic_result = logic_interpreter.interpret(candidate.code, function_name, context)
                    analysis_results['logic_interpretation'][i] = logic_result
                except Exception as e:
                    if self.debug:
                        print(f"♣ Logic interpretation error for candidate {i}: {e}")
                    analysis_results['logic_interpretation'][i] = {'score': 0.5, 'interpretation': 'Analysis failed'}
                
                # Algorithm generation
                try:
                    algorithm_result = algorithm_generator.generate(candidate.code, function_name)
                    analysis_results['algorithm'][i] = algorithm_result
                except Exception as e:
                    if self.debug:
                        print(f"♣ Algorithm generation error for candidate {i}: {e}")
                    analysis_results['algorithm'][i] = {'steps': [], 'summary': 'Generation failed'}
            
            if self.debug:
                print(f"♣ Completed analysis for {len(candidates)} candidates")
                
        except Exception as e:
            if self.debug:
                print(f"♣ Error initializing analyzers: {e}")
                import traceback
                traceback.print_exc()
        
        return analysis_results
    
    def _generate_dashboard(
        self,
        context: Dict[str, Any],
        candidates: list,
        scores: list,
        winner,
        winner_score,
        analysis_results: Dict[str, Any]
    ) -> None:
        """
        Generate the enhanced interactive dashboard.
        
        Args:
            context: Exception context
            candidates: List of candidates
            scores: List of scores
            winner: Winning candidate
            winner_score: Winner's score
            analysis_results: All analysis results
        """
        try:
            # Check if dashboard is enabled
            dashboard_config = self.config.get('DASHBOARD_CONFIG', {})
            if not dashboard_config.get('enabled', True):
                if self.debug:
                    print("♣ Dashboard generation disabled")
                return
            
            if self.debug:
                print("♣ Generating enhanced interactive dashboard...")
            
            # Import dashboard builder
            from ..dashboard import DashboardBuilder
            
            # Initialize builder
            builder = DashboardBuilder(self.config)
            
            # Build dashboard
            dashboard_path = builder.build(
                context=context,
                candidates=candidates,
                scores=scores,
                winner=winner,
                winner_score=winner_score,
                analysis_results=analysis_results
            )
            
            if dashboard_path and self.debug:
                print(f"♣ Dashboard generated: {dashboard_path}")
            
        except Exception as e:
            # Dashboard generation should never interrupt the repair workflow
            if self.debug:
                print(f"♣ Warning: Dashboard generation failed: {str(e)}")
                import traceback
                traceback.print_exc()
