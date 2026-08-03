from demonstration.benchmark_suite import generate_cvrp_instance, qubo_projection_solver
import sys
sys.path.insert(0, r'e:\A.B.S.O.L.U.T.E')

inst = generate_cvrp_instance('Test', 5, 1000)
print(f'Instance: n={inst.n_customers}, capacity={inst.capacity}')
try:
    routes, dist, stats = qubo_projection_solver(inst)
    print(f'Routes: {routes}')
    print(f'Distance: {dist:.2f}')
    print(f'Feasible: {stats["feasible_after"]}')
except Exception as e:
    print(f'Error: {e}')
    import traceback
    traceback.print_exc()
