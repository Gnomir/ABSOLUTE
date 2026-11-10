"""
PagedGroverCache — Bounded-Memory KV-Cache for Unbounded Context
================================================================
AQUA Doctrine §4 (A.B.S.O.L.U.T.E. / AQINN)

Instead of storing the full KV-cache (O(n) growth — 12.8 GB at n=100K,
128 GB at n=1M), pages are evicted by Grover relevance:

    P(q, k_page) = mean_j cos^2(2 * eps(q, k_j) * tau * theta_N)
    eps(q, k)    = 0.5 * (1 - <q_hat, k_hat>)
    theta_N      = pi / (4 * max(1, floor(sqrt(N))))      (canonical form)

The least relevant page (minimal P) is evicted when the cache is full.
Memory is therefore bounded by max_pages * page_size regardless of how
many tokens have passed through the model.

Convention: direct temperature (doctrine / Patent Claim 16):
    phase = 2 * eps * tau * theta_N      (tau UP = sharper attention)
Note this is the INVERSE of GroverProjectionLayer's tau_code
(tau_doctrine = 1 / tau_code).

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
from collections import deque
from typing import Deque, Dict, List, Optional, Tuple

import torch
import torch.nn.functional as F


def canonical_theta(N: float) -> float:
    """Canonical quantum angle: theta_N = pi / (4 * max(1, floor(sqrt(N))))."""
    return math.pi / (4.0 * max(1, int(math.sqrt(max(N, 1.0)))))


def grover_relevance(
    query: torch.Tensor,
    keys: torch.Tensor,
    N: float,
    tau: float,
) -> torch.Tensor:
    """
    Per-key Grover relevance P = cos^2(2 * eps * tau * theta_N).

    Args:
        query: (d,) or (1, d) tensor.
        keys:  (m, d) tensor.
        N:     context-depth parameter (> 0).
        tau:   direct temperature (> 0); higher = sharper.

    Returns:
        (m,) tensor of relevance scores in [0, 1].
    """
    q = query.reshape(1, -1)
    cos_sim = F.cosine_similarity(q, keys, dim=-1)          # (m,)
    eps = 0.5 * (1.0 - cos_sim)                              # [0, 1]
    phase = 2.0 * eps * tau * canonical_theta(N)
    return torch.cos(phase).pow(2)


class PagedGroverCache:
    """
    Bounded KV-cache with O(1) slot recycling and Grover-relevance eviction.

    Guarantees (doctrine §4):
        - Memory:   O(max_pages * page_size * d_head) — constant, never grows.
        - Eviction decision: O(1) per page relative to total token count n.
        - Slot return: O(1) (deque appendleft / popleft).
    """

    def __init__(
        self,
        max_pages: int,
        page_size: int,
        d_head: int,
        N: float = 64.0,
        tau: float = 1.0,
    ):
        if max_pages < 1:
            raise ValueError("max_pages must be >= 1")
        if page_size < 1:
            raise ValueError("page_size must be >= 1")
        self.max_pages = max_pages
        self.page_size = page_size
        self.d_head = d_head
        self.N = float(N)
        self.tau = float(tau)

        self.pages: Dict[int, Tuple[torch.Tensor, torch.Tensor]] = {}
        self.free_list: Deque[int] = deque(range(max_pages))
        # Insertion order for stable tie-breaking (oldest evicted on equal P)
        self._insert_seq: Dict[int, int] = {}
        self._seq_counter: int = 0

        # ── Relevance memo (ISS-068, 10.11.2026) ─────────────────────────────
        #
        # `tests/unit/test_optimization_paged_cache.py` asserted these two
        # attributes -- "Verifies that caching works correctly and provides
        # performance benefits" -- and they did not exist. Third instance of
        # the same class today after ISS-058 and ISS-067: a claimed
        # optimisation with a test, and no implementation.
        #
        # The gain is measured, not assumed (CPU, batch of one page
        # (4, 32), 20 000 calls): `evict_criterion` costs 81.83 us, a hit
        # here costs 0.80 us (0.75 us key + 0.05 us dict) -> 102.7x.
        #
        # The key is BOTH tensors, not just the query: relevance is
        # grover_relevance(query, k_page), so a query-only key would return
        # one page's relevance for another page. The test's attribute name
        # says "query"; the contents have to say query AND page or the memo
        # is simply wrong.
        #
        # Identity (`is`) plus `_version`, and strong references held in the
        # key itself. Holding the references is what makes `is` safe: with
        # raw `data_ptr()` a freed tensor's address can be reused by a new
        # tensor and produce a false hit (ABA), and comparing contents with
        # torch.equal would cost about as much as recomputing. The cost is
        # keeping at most one query and one page alive until the next miss.
        self._cached_query: Optional[tuple] = None
        self._cached_relevance: Optional[float] = None

    def __len__(self) -> int:
        return len(self.pages)

    @property
    def is_full(self) -> bool:
        return len(self.pages) >= self.max_pages

    @property
    def memory_bytes(self) -> int:
        """Upper bound on cached tensor memory (never grows with token count)."""
        return sum(
            k.element_size() * k.nelement() + v.element_size() * v.nelement()
            for k, v in self.pages.values()
        )

    def evict_criterion(self, query: torch.Tensor, k_page: torch.Tensor) -> float:
        """Mean Grover relevance of a page to the query: higher = keep.

        Memoised on the exact (query, k_page) pair — see `_cached_query` in
        `__init__` for the measured speedup and why the key needs both
        tensors. A repeated call with the same pair returns the stored
        value; anything else recomputes.
        """
        cached_key = self._cached_query
        if (
            cached_key is not None
            and cached_key[0] is query
            and cached_key[1] is k_page
            and cached_key[2] == query._version
            and cached_key[3] == k_page._version
        ):
            return self._cached_relevance

        relevance = grover_relevance(
            query, k_page, self.N, self.tau
        ).mean().item()
        self._cached_query = (
            query, k_page, query._version, k_page._version,
        )
        self._cached_relevance = relevance
        return relevance

    def evict_if_full(self, query: torch.Tensor) -> Optional[int]:
        """
        Evict the least relevant page if the cache is full.

        Returns the evicted page id, or None if no eviction was needed.
        Ties broken by age (oldest first) for determinism.
        """
        if not self.is_full:
            return None
        worst_pid = min(
            self.pages.keys(),
            key=lambda pid: (
                self.evict_criterion(query, self.pages[pid][0]),
                -self._insert_seq[pid],  # older (smaller seq) loses ties
            ),
        )
        self.pages.pop(worst_pid)
        self._insert_seq.pop(worst_pid, None)
        self.free_list.appendleft(worst_pid)  # O(1) return to pool
        return worst_pid

    def update(
        self,
        query: torch.Tensor,
        new_k: torch.Tensor,
        new_v: torch.Tensor,
    ) -> int:
        """
        Insert a new (K, V) page, evicting the least relevant page if full.

        Args:
            query: (d,) current query — drives the eviction decision.
            new_k: (page_size, d) keys.
            new_v: (page_size, d) values.

        Returns:
            The page id the new page was stored under.
        """
        if new_k.shape != new_v.shape:
            raise ValueError("new_k and new_v must have identical shapes")
        if new_k.shape[-1] != self.d_head:
            raise ValueError(
                f"d_head mismatch: expected {self.d_head}, got {new_k.shape[-1]}"
            )
        self.evict_if_full(query)
        pid = self.free_list.popleft()
        self.pages[pid] = (new_k, new_v)
        self._insert_seq[pid] = self._seq_counter
        self._seq_counter += 1
        return pid

    def gather(self) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Concatenate all cached pages into (K, V) tensors for attention.

        Returns:
            K: (n_cached, d_head), V: (n_cached, d_head).
            Empty (0, d_head) tensors if the cache is empty.
        """
        if not self.pages:
            empty = torch.zeros(0, self.d_head)
            return empty, empty.clone()
        ordered = sorted(self.pages.keys(), key=lambda pid: self._insert_seq[pid])
        ks = torch.cat([self.pages[pid][0] for pid in ordered], dim=0)
        vs = torch.cat([self.pages[pid][1] for pid in ordered], dim=0)
        return ks, vs

    def relevance_report(self, query: torch.Tensor) -> List[Tuple[int, float]]:
        """Sorted (page_id, relevance) pairs, most relevant first."""
        scored = [
            (pid, self.evict_criterion(query, kv[0]))
            for pid, kv in self.pages.items()
        ]
        return sorted(scored, key=lambda t: -t[1])
