"""Translasi urutan kontrol reference/ACVRP_Solver.java:192–310.

Tidak ada greedy, pengurutan jarak, epsilon, lower bound sisi keluar, atau cache
subset. Event/counter tambahan tidak mengubah cabang dan nodesExplored Java.
"""
import math
import time
from .cvrp_solver import Cancelled


def solve(data, algorithm='brute_force', cancel=None, progress=None, trace=None):
    if algorithm not in ('brute_force', 'pruning'):
        raise ValueError('Algoritma tidak dikenal.')
    if len(data.capacities) != 2 or data.capacities[0] != data.capacities[1]:
        raise ValueError('Implementasi Java mensyaratkan dua kendaraan berkapasitas sama.')
    pruning = algorithm == 'pruning'
    n, capacity, demand, dist = len(data.ids)-1, data.capacities[0], data.demands, data.distances
    if any(not math.isfinite(x) or x < 0 for row in dist for x in row):
        raise ValueError('Jarak harus terhingga dan nonnegatif untuk distance pruning Java.')
    best = math.inf
    best_routes = ([], [])
    best_node = None
    states = complete = capacity_rejections = 0
    cuts = dict(distance_entry=0, symmetry=0, distance_child=0,
                remaining_capacity=0, distance_return=0)
    visited = [False]*(n+1)
    route1, route2 = [], []

    def emit(kind, node_id, parent_id, vehicle, node, load, cost, remaining,
             depth, *, candidate=None, proposed_cost=None, reason='', tree_id=None):
        if trace is not None:
            trace(dict(kind=kind, node_id=node_id, parent_id=parent_id,
                       tree_id=tree_id if tree_id is not None else node_id,
                       vehicle=vehicle, current=node, load=load, capacity=capacity,
                       cost=cost, remaining_demand=remaining, depth=depth,
                       candidate=candidate, proposed_cost=proposed_cost, reason=reason,
                       unvisited=() if kind=='done' and math.isfinite(best) else tuple(i for i in range(1, n+1) if not visited[i]),
                       routes=(tuple(route1), tuple(route2)), best=best,
                       best_routes=tuple(tuple(r) for r in best_routes),
                       states=states, complete_routes=complete,
                       pruned=sum(cuts.values()), prune_counts=cuts.copy(),
                       capacity_rejections=capacity_rejections))

    def backtrack(vehicle, curr_node, curr_load, curr_dist, visited_count,
                  rem_demand, parent=None, depth=0):
        nonlocal states, complete, best, best_routes, best_node, capacity_rejections
        # Java: nodesExplored++ sebelum seluruh guard/base case.
        states += 1
        node_id = states
        if states % 16384 == 0:
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            if progress is not None:
                progress(states, dict(states=states, best=best, cost=curr_dist,
                                      vehicle=vehicle, current=curr_node, load=curr_load,
                                      capacity=capacity, remaining_demand=rem_demand,
                                      unvisited=tuple(i for i in range(1,n+1) if not visited[i]),
                                      routes=(tuple(route1),tuple(route2)),
                                      pruned=sum(cuts.values()), capacity_rejections=capacity_rejections))
        if trace is not None:
            emit('visit', node_id, parent, vehicle, curr_node, curr_load,
                 curr_dist, rem_demand, depth)
        if pruning and curr_dist >= best:
            cuts['distance_entry'] += 1
            if trace is not None:
                emit('prune', node_id, parent, vehicle, curr_node, curr_load,
                     curr_dist, rem_demand, depth, reason='distance_entry')
            return
        if visited_count == n:
            complete += 1
            total = curr_dist + dist[curr_node][0]
            if trace is not None:
                emit('return_depot', node_id, parent, vehicle, curr_node, curr_load,
                     curr_dist, rem_demand, depth, proposed_cost=total, reason='final_return')
            improved = total < best
            if improved:
                best = total
                best_routes = (route1[:], route2[:])
                best_node = node_id
            if trace is not None:
                emit('improve' if improved else 'complete', node_id, parent, vehicle,
                     0, curr_load, total, rem_demand, depth, reason='final_return')
            return
        # Java: indeks Excel naik; tidak diurutkan berdasarkan jarak.
        for next_node in range(1, n+1):
            if not visited[next_node]:
                if curr_load + demand[next_node] <= capacity:
                    if pruning and vehicle == 2 and not route2 and next_node < route1[0]:
                        cuts['symmetry'] += 1
                        if trace is not None:
                            emit('prune', node_id, node_id, vehicle, curr_node, curr_load,
                                 curr_dist, rem_demand, depth+1, candidate=next_node,
                                 reason='symmetry', tree_id=f'{node_id}:sym:{next_node}')
                        continue
                    new_dist = curr_dist + dist[curr_node][next_node]
                    if pruning and new_dist >= best:
                        cuts['distance_child'] += 1
                        if trace is not None:
                            emit('prune', node_id, node_id, vehicle, curr_node, curr_load,
                                 curr_dist, rem_demand, depth+1, candidate=next_node,
                                 proposed_cost=new_dist, reason='distance_child',
                                 tree_id=f'{node_id}:dist:{next_node}')
                        continue
                    visited[next_node] = True
                    route = route1 if vehicle == 1 else route2
                    route.append(next_node)
                    backtrack(vehicle, next_node, curr_load+demand[next_node],
                              new_dist, visited_count+1, rem_demand-demand[next_node],
                              node_id, depth+1)
                    route.pop()
                    visited[next_node] = False
                    if trace is not None:
                        emit('backtrack', node_id, parent, vehicle, curr_node, curr_load,
                             curr_dist, rem_demand, depth, candidate=next_node)
                else:
                    # Java memeriksa kapasitas juga pada Brute Force; anak ini
                    # tidak dipanggil, sehingga nodesExplored tidak bertambah.
                    capacity_rejections += 1
                    if trace is not None:
                        emit('capacity', node_id, node_id, vehicle, curr_node, curr_load,
                             curr_dist, rem_demand, depth+1, candidate=next_node,
                             reason='capacity', tree_id=f'{node_id}:cap:{next_node}')
        # Java: opsi pergantian kendaraan setelah semua opsi A selesai.
        if vehicle == 1 and route1:
            if pruning and rem_demand > capacity:
                cuts['remaining_capacity'] += 1
                if trace is not None:
                    emit('prune', node_id, parent, vehicle, curr_node, curr_load,
                         curr_dist, rem_demand, depth, reason='remaining_capacity')
                return
            return_dist = curr_dist + dist[curr_node][0]
            if pruning and return_dist >= best:
                cuts['distance_return'] += 1
                if trace is not None:
                    emit('prune', node_id, parent, vehicle, curr_node, curr_load,
                         curr_dist, rem_demand, depth, proposed_cost=return_dist,
                         reason='distance_return')
                return
            if trace is not None:
                emit('return_depot', node_id, parent, vehicle, curr_node, curr_load,
                     curr_dist, rem_demand, depth, proposed_cost=return_dist, reason='switch_return')
                emit('switch', node_id, parent, 2, 0, 0, return_dist, rem_demand, depth)
            backtrack(2, 0, 0, return_dist, visited_count, rem_demand, node_id, depth+1)
            if trace is not None:
                emit('backtrack', node_id, parent, vehicle, curr_node, curr_load,
                     curr_dist, rem_demand, depth, reason='switch_return')

    if cancel is not None and cancel.is_set():
        raise Cancelled()
    emit('start', None, None, 1, 0, 0, 0.0, sum(demand), 0)
    started = time.perf_counter()
    backtrack(1, 0, 0, 0.0, 0, sum(demand))
    elapsed = time.perf_counter()-started
    result = dict(algorithm=algorithm, engine='ACVRP_Solver.java translation',
                  total_distance_m=best, elapsed_s=elapsed, states=states,
                  complete_routes=complete, pruned=sum(cuts.values()),
                  pruning_counts=cuts, capacity_rejections=capacity_rejections, routes=[])
    for i, route in enumerate(best_routes):
        stops = [0]+route+[0]
        result['routes'].append(dict(vehicle=data.vehicles[i], capacity=capacity,
                                     load=sum(demand[j] for j in route),
                                     distance_m=sum(dist[a][b] for a, b in zip(stops, stops[1:])),
                                     stops=[data.ids[j] for j in stops]))
    if trace is not None:
        emit('done', best_node, None, 2 if best_routes[1] else 1, 0,
             sum(demand[j] for j in best_routes[1] if j) if best_routes[1] else sum(demand[j] for j in best_routes[0]), best, 0, 0)
    return result
