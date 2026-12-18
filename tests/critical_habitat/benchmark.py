"""Run with python -m tests.critical_habitat.benchmark from the repository root."""
from collections import deque
from statistics import median
from time import perf_counter

from features.critical_habitat.feature import _graph, _tarjan


def bfs(graph, removed=None):
    unseen = set(graph)
    unseen.discard(removed)
    sizes = []
    while unseen:
        queue = deque([unseen.pop()])
        n = 0
        while queue:
            n += 1
            for v in graph[queue.popleft()]:
                if v in unseen:
                    unseen.remove(v)
                    queue.append(v)
        sizes.append(n)
    return sorted(sizes, reverse=True)


def brute(graph):
    before = len(bfs(graph))
    return {node for node in graph if len(bfs(graph, node)) > before}


def measure(function, graph, repeats=5):
    samples = []
    for _ in range(repeats):
        start = perf_counter()
        answer = function(graph)
        samples.append(1000 * (perf_counter() - start))
    return answer, median(samples)


def benchmark():
    for side in (10, 20, 30):
        # Solid habitat with a vertical barrier and one gap.
        grid = [[int(c != side // 2 or r == side // 2) for c in range(side)]
                for r in range(side)]
        graph = _graph(grid, 0.5)
        cuts, fast = measure(lambda g: set(_tarjan(g)[2]), graph)
        reference, slow = measure(brute, graph)
        assert cuts == reference
        print(f"{side}x{side}  V={len(graph)}  cuts={len(cuts)}  "
              f"DFS={fast:.4f} ms  BFS={slow:.4f} ms")


if __name__ == "__main__":
    benchmark()
