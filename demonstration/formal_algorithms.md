# Formal Algorithms for Dissertation

## Algorithm 1: Feasibility Projection Operator Π

```
ALGORITHM: ProjectFeasible(x, N, T, R, demands, capacity, dist)

INPUT:
    x       : binary vector of length N·T·R
    N       : number of customers
    T       : max positions per route
    R       : number of routes
    demands : array of customer demands
    capacity: vehicle capacity Q
    dist    : distance matrix (N+1)×(N+1)

OUTPUT:
    x'      : feasible binary vector (if feasible solution exists)

BEGIN
    // Step 1: Decode assignments
    FOR each customer i = 0 to N-1:
        assignments[i] = {(t, r) : x[idx(i,t,r)] = 1}
    
    // Step 2: Remove duplicates (keep first)
    FOR each customer i = 0 to N-1:
        IF |assignments[i]| > 1:
            kept[i] = min(assignments[i])  // lexicographic min
        ELSE IF |assignments[i]| = 1:
            kept[i] = assignments[i][0]
    
    // Step 3: Resolve position conflicts
    FOR each route r = 0 to R-1:
        FOR each position t = 0 to T-1:
            customers_at = {i : kept[i] = (t, r)}
            IF |customers_at| > 1:
                FOR each i in customers_at \ {first}:
                    REMOVE kept[i]
    
    // Step 4: Assign unvisited (cheapest insertion)
    unvisited = {i : i not in kept}
    FOR each i in unvisited:
        best_cost = ∞
        FOR each route r = 0 to R-1:
            IF demand(r) + demands[i] ≤ capacity:
                FOR each position t = 0 to T-1:
                    IF (t, r) not occupied:
                        cost = dist[0][i+1]
                        IF cost < best_cost:
                            best_cost = cost
                            best_pos = (t, r)
        IF best_pos ≠ NULL:
            kept[i] = best_pos
    
    // Step 5: Fix capacity violations
    REPEAT until no moves:
        overloaded = {r : demand(r) > capacity}
        IF overloaded = ∅: BREAK
        FOR each r in overloaded:
            Sort customers by demand (ascending)
            FOR each customer i in route r:
                FOR each target route r' ≠ r:
                    IF demand(r') + demands[i] ≤ capacity:
                        FIND available position (t, r')
                        MOVE i to (t, r')
                        BREAK
    
    // Step 6: Re-encode
    x' = [0]^(N·T·R)
    FOR each (i, (t, r)) in kept:
        x'[idx(i,t,r)] = 1
    
    RETURN x'
END
```

---

## Algorithm 2: Coupled Fixpoint Iteration T = Π ∘ L

```
ALGORITHM: CoupledFixpoint(x₀, Q, N, T, R, demands, capacity, dist)

INPUT:
    x₀      : initial binary vector
    Q       : QUBO matrix (n×n)
    N, T, R : problem dimensions
    demands, capacity, dist : problem data

OUTPUT:
    x*      : fixed point (feasible solution)
    history : list of (energy, feasibility, score) per iteration

BEGIN
    x ← x₀
    t ← 0
    
    REPEAT:
        // Local search step L
        x_L ← LocalSearch(x, Q, N, T, R, demands, capacity)
        
        // Projection step Π
        x_new ← ProjectFeasible(x_L, N, T, R, demands, capacity, dist)
        
        // Compute metrics
        H ← Energy(x_new, Q)
        d ← FeasibilityDistance(x_new, N, T, R, demands, capacity)
        P ← CoupledScore(H, d)
        
        APPEND (H, d, P) to history
        
        // Check convergence
        IF Hamming(x_new, x) = 0:
            BREAK  // Fixed point reached
        
        x ← x_new
        t ← t + 1
        
        IF t ≥ MAX_ITERATIONS:
            BREAK
    
    RETURN x, history
END
```

---

## Algorithm 3: Local Search L (1-opt)

```
ALGORITHM: LocalSearch(x, Q, N, T, R, demands, capacity)

INPUT:
    x       : current binary vector
    Q       : QUBO matrix
    N, T, R : problem dimensions

OUTPUT:
    x'      : locally improved binary vector

BEGIN
    x' ← x
    H_current ← Energy(x', Q)
    improved ← TRUE
    
    WHILE improved:
        improved ← FALSE
        
        FOR each bit position k = 0 to n-1:
            // Flip bit k
            x_trial ← x'
            x_trial[k] ← 1 - x_trial[k]
            
            // Compute new energy
            H_trial ← Energy(x_trial, Q)
            
            // Accept if better
            IF H_trial < H_current:
                x' ← x_trial
                H_current ← H_trial
                improved ← TRUE
    
    RETURN x'
END
```

---

## Algorithm 4: Feasibility Analysis

```
ALGORITHM: AnalyzeFeasibility(x, N, T, R, demands, capacity)

INPUT:
    x       : binary vector
    N, T, R : problem dimensions
    demands : customer demands
    capacity: vehicle capacity Q

OUTPUT:
    report  : feasibility report with distance d(x, Ω_valid)

BEGIN
    // Count violations
    U ← 0  // unvisited customers
    D ← 0  // duplicate assignments
    C ← 0  // capacity violations
    P ← 0  // position conflicts
    E ← 0  // excess demand
    
    FOR each customer i = 0 to N-1:
        count ← Σ_t Σ_r x[idx(i,t,r)]
        IF count = 0: U ← U + 1
        IF count > 1: D ← D + (count - 1)
    
    FOR each route r = 0 to R-1:
        demand_r ← Σ_i Σ_t x[idx(i,t,r)] · demands[i]
        IF demand_r > capacity:
            C ← C + 1
            E ← E + (demand_r - capacity)
    
    FOR each position (t, r):
        count ← Σ_i x[idx(i,t,r)]
        IF count > 1: P ← P + (count - 1)
    
    // Compute weighted distance
    d ← 3·U + 2·D + 2·C + 1·P + E/capacity
    
    RETURN {unvisited: U, duplicates: D, capacity_violations: C,
            position_conflicts: P, feasibility_distance: d,
            is_feasible: (d = 0)}
END
```

---

## Complexity Summary

| Algorithm | Time | Space |
|-----------|------|-------|
| Π (Projection) | O(N·R·T) = O(n) | O(n) |
| L (Local Search) | O(P·n²) | O(n) |
| T = Π ∘ L (one iter) | O(n²) | O(n²) |
| Full convergence | O((N+R)·n²) = O(N⁵) | O(n²) |

Where:
- n = N·T·R = number of QUBO variables
- P = number of local search passes
- Convergence in O(N+R) iterations (Theorem C)
