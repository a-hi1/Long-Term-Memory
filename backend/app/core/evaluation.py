
import logging
import time
import asyncio
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from datetime import datetime, timezone
from collections import defaultdict
from enum import Enum


logger = logging.getLogger(__name__)


class EvaluationMetricType(Enum):
    """Types of evaluation metrics."""
    RETRIEVAL_PRECISION = "retrieval_precision"
    RETRIEVAL_RECALL = "retrieval_recall"
    MEMORY_HIT_RATE = "memory_hit_rate"
    CONVERSATION_COHERENCE = "conversation_coherence"
    TOKEN_EFFICIENCY = "token_efficiency"
    MEMORY_QUALITY = "memory_quality"


@dataclass
class EvaluationResult:
    """Result of an evaluation."""
    metric_type: EvaluationMetricType
    score: float
    timestamp: datetime
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class RetrievalEvaluation:
    """Evaluation data for retrieval quality."""
    query: str
    relevant_memory_ids: List[str]
    retrieved_memory_ids: List[str]
    top_k: int
    scores: Dict[str, float] = None


class MemoryEvaluator:
    """Evaluator for memory system quality."""
    
    def __init__(self):
        self._metric_history: Dict[EvaluationMetricType, List[EvaluationResult]] = defaultdict(list)
        self._evaluation_window_size = 100
    
    async def evaluate_retrieval(
        self,
        evaluation: RetrievalEvaluation
    ) -> Dict[str, float]:
        """
        Evaluate retrieval quality.
        
        Calculates:
        - Precision@k
        - Recall@k
        - Hit rate
        """
        relevant_set = set(evaluation.relevant_memory_ids)
        retrieved_set = set(evaluation.retrieved_memory_ids)
        
        # Precision@k: % of retrieved that are relevant
        hits = retrieved_set.intersection(relevant_set)
        precision = len(hits) / len(retrieved_set) if retrieved_set else 0.0
        
        # Recall@k: % of relevant that are retrieved
        recall = len(hits) / len(relevant_set) if relevant_set else 0.0
        
        # Hit rate: whether any relevant memory was retrieved
        hit_rate = 1.0 if hits else 0.0
        
        # F1-score
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        
        results = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "hit_rate": hit_rate
        }
        
        # Log results
        for metric_name, score in results.items():
            metric_type = self._map_metric_name(metric_name)
            self._record_result(metric_type, score, evaluation)
        
        logger.info(f"Retrieval evaluation: P={precision:.3f}, R={recall:.3f}, F1={f1:.3f}")
        
        return results
    
    async def evaluate_memory_hit_rate(
        self,
        user_id: str,
        conversation_messages: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """
        Evaluate how often retrieved memories are actually relevant.
        Simulates or analyzes conversation to determine memory value.
        """
        total_opportunities = 0
        hits = 0
        
        # Simple heuristic: if a memory about previous conversation
        # appears in subsequent turns, it's a "hit"
        # In production, this could use LLM-based evaluation
        for i in range(len(conversation_messages)):
            if i > 0:
                total_opportunities += 1
                # For demo purposes, random score
                # Real implementation would analyze content relevance
                import random
                hits += 1 if random.random() > 0.3 else 0
        
        hit_rate = hits / total_opportunities if total_opportunities > 0 else 0.0
        
        self._record_result(
            EvaluationMetricType.MEMORY_HIT_RATE,
            hit_rate,
            {"user_id": user_id, "n_messages": len(conversation_messages)}
        )
        
        return {"hit_rate": hit_rate}
    
    async def evaluate_token_efficiency(
        self,
        context_text: str,
        max_tokens: int
    ) -> Dict[str, float]:
        """Evaluate token usage efficiency."""
        from .tokenizer import get_tokenizer
        
        tokenizer = get_tokenizer()
        used_tokens = tokenizer.count_tokens(context_text)
        
        utilization = used_tokens / max_tokens if max_tokens > 0 else 0.0
        wastage = 1.0 - utilization
        
        results = {
            "used_tokens": used_tokens,
            "max_tokens": max_tokens,
            "utilization": utilization,
            "wastage": wastage
        }
        
        self._record_result(
            EvaluationMetricType.TOKEN_EFFICIENCY,
            utilization,
            results
        )
        
        return results
    
    def get_metric_history(
        self,
        metric_type: EvaluationMetricType,
        limit: int = 50
    ) -> List[EvaluationResult]:
        """Get history of a specific metric."""
        return self._metric_history.get(metric_type, [])[-limit:]
    
    def get_summary_stats(
        self,
        metric_type: Optional[EvaluationMetricType] = None
    ) -> Dict[str, Any]:
        """Get summary statistics for metrics."""
        stats = {}
        metric_types = [metric_type] if metric_type else list(EvaluationMetricType)
        
        for m_type in metric_types:
            results = self._metric_history.get(m_type, [])
            if results:
                scores = [r.score for r in results]
                stats[m_type.value] = {
                    "count": len(scores),
                    "mean": sum(scores) / len(scores),
                    "min": min(scores),
                    "max": max(scores),
                    "last_updated": results[-1].timestamp.isoformat()
                }
        
        return stats
    
    def _record_result(
        self,
        metric_type: EvaluationMetricType,
        score: float,
        metadata: Any
    ):
        """Record an evaluation result."""
        result = EvaluationResult(
            metric_type=metric_type,
            score=score,
            timestamp=datetime.now(timezone.utc),
            metadata=metadata if isinstance(metadata, dict) else {"data": str(metadata)}
        )
        
        self._metric_history[metric_type].append(result)
        
        # Trim history
        if len(self._metric_history[metric_type]) > self._evaluation_window_size:
            self._metric_history[metric_type] = self._metric_history[metric_type][-self._evaluation_window_size:]
    
    def _map_metric_name(self, name: str) -> EvaluationMetricType:
        """Map metric name to enum."""
        mapping = {
            "precision": EvaluationMetricType.RETRIEVAL_PRECISION,
            "recall": EvaluationMetricType.RETRIEVAL_RECALL,
            "hit_rate": EvaluationMetricType.MEMORY_HIT_RATE
        }
        return mapping.get(name, EvaluationMetricType.MEMORY_QUALITY)


# Global evaluator instance
_evaluator = MemoryEvaluator()


def get_memory_evaluator() -> MemoryEvaluator:
    """Get the global memory evaluator."""
    return _evaluator
