PATTERNS = {
    "two_pointers": {
        "name": "Two Pointers",
        "emoji": "👉👈",
        "category": "Array",
        "description": "Two pointers that move through data from opposite ends (or same direction) to efficiently solve pair/triplet and partition problems.",
        "when_to_use": [
            "Find a pair with a given sum in a sorted array",
            "Remove duplicates from a sorted array in-place",
            "Check if a string is a palindrome",
            "Partition an array (e.g., Dutch national flag)",
            "Three-sum / k-sum problems",
        ],
        "complexity": {"time": "O(n)", "space": "O(1)"},
        "template": {
            "python": """def two_pointers(arr, target):
    left, right = 0, len(arr) - 1
    while left < right:
        current = arr[left] + arr[right]
        if current == target:
            return [left, right]
        elif current < target:
            left += 1
        else:
            right -= 1
    return []""",
        },
        "key_insight": "Avoid O(n²) brute force by eliminating impossible pairs in O(1) using sorted-order guarantees.",
        "examples": ["Two Sum II", "3Sum", "Container With Most Water", "Valid Palindrome", "Trapping Rain Water"],
        "visualization_type": "array",
    },
    "sliding_window": {
        "name": "Sliding Window",
        "emoji": "🪟",
        "category": "Array / String",
        "description": "Maintain a dynamic window over contiguous elements and slide it to avoid recomputing from scratch.",
        "when_to_use": [
            "Maximum/minimum sum subarray of size k",
            "Longest substring with at most k distinct characters",
            "Minimum window substring",
            "Find all anagrams in a string",
        ],
        "complexity": {"time": "O(n)", "space": "O(1) or O(k)"},
        "template": {
            "python": """def sliding_window(s, k):
    left = 0
    window = {}   # or a Counter
    result = 0
    for right in range(len(s)):
        # expand window
        window[s[right]] = window.get(s[right], 0) + 1
        # shrink window when invalid
        while len(window) > k:
            window[s[left]] -= 1
            if window[s[left]] == 0:
                del window[s[left]]
            left += 1
        result = max(result, right - left + 1)
    return result""",
        },
        "key_insight": "Grow the window by advancing `right`; shrink by advancing `left` when the window violates a constraint.",
        "examples": ["Longest Substring Without Repeating Characters", "Minimum Window Substring", "Fruit Into Baskets"],
        "visualization_type": "array",
    },
    "binary_search": {
        "name": "Binary Search",
        "emoji": "🔍",
        "category": "Array",
        "description": "Eliminate half the search space each step by comparing with the midpoint.",
        "when_to_use": [
            "Search in a sorted array",
            "Find first/last position of element",
            "Search in rotated sorted array",
            "Binary search on the answer (min/max feasible value)",
        ],
        "complexity": {"time": "O(log n)", "space": "O(1)"},
        "template": {
            "python": """def binary_search(arr, target):
    lo, hi = 0, len(arr) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1

# Binary search on answer template
def feasible(mid): ...

def bs_on_answer(lo, hi):
    while lo < hi:
        mid = (lo + hi) // 2
        if feasible(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo""",
        },
        "key_insight": "Use `lo < hi` + `hi = mid` for 'find minimum feasible'. Use `lo <= hi` + return inside for exact match.",
        "examples": ["Binary Search", "Find Minimum in Rotated Sorted Array", "Koko Eating Bananas", "Search a 2D Matrix"],
        "visualization_type": "array",
    },
    "hash_map": {
        "name": "Hash Map / Hash Set",
        "emoji": "🗂️",
        "category": "Array / String",
        "description": "Trade space for O(1) lookups to reduce time from O(n²) to O(n).",
        "when_to_use": [
            "Two Sum (find complement)",
            "Count frequencies",
            "Detect duplicates",
            "Group anagrams",
            "Subarray sum equals k (prefix sum + hash map)",
        ],
        "complexity": {"time": "O(n)", "space": "O(n)"},
        "template": {
            "python": """from collections import defaultdict, Counter

# Two-sum pattern
def two_sum(nums, target):
    seen = {}
    for i, n in enumerate(nums):
        if target - n in seen:
            return [seen[target - n], i]
        seen[n] = i

# Prefix-sum + hash map
def subarray_sum(nums, k):
    count = 0
    prefix = 0
    freq = {0: 1}
    for n in nums:
        prefix += n
        count += freq.get(prefix - k, 0)
        freq[prefix] = freq.get(prefix, 0) + 1
    return count""",
        },
        "key_insight": "Store 'what you've seen so far' (index, prefix sum, frequency) so you can answer queries in O(1).",
        "examples": ["Two Sum", "Group Anagrams", "Subarray Sum Equals K", "Longest Consecutive Sequence"],
        "visualization_type": "none",
    },
    "stack": {
        "name": "Stack / Monotonic Stack",
        "emoji": "📚",
        "category": "Array / String",
        "description": "Use a stack (often monotonically increasing/decreasing) to find next greater/smaller elements or match brackets.",
        "when_to_use": [
            "Valid parentheses / bracket matching",
            "Next greater element",
            "Daily temperatures",
            "Largest rectangle in histogram",
            "Evaluate reverse Polish notation",
        ],
        "complexity": {"time": "O(n)", "space": "O(n)"},
        "template": {
            "python": """# Monotonic decreasing stack — next greater element
def next_greater(nums):
    result = [-1] * len(nums)
    stack = []  # stores indices
    for i, n in enumerate(nums):
        while stack and nums[stack[-1]] < n:
            result[stack.pop()] = n
        stack.append(i)
    return result""",
        },
        "key_insight": "Pop the stack whenever the invariant (increasing or decreasing) is violated — that pop event is the answer.",
        "examples": ["Daily Temperatures", "Largest Rectangle in Histogram", "Valid Parentheses", "Min Stack"],
        "visualization_type": "array",
    },
    "bfs": {
        "name": "BFS (Breadth-First Search)",
        "emoji": "🌊",
        "category": "Graph / Tree",
        "description": "Explore nodes level-by-level using a queue. Guarantees shortest path in unweighted graphs.",
        "when_to_use": [
            "Shortest path in unweighted graph/grid",
            "Level-order traversal of a tree",
            "Word ladder / transformation sequences",
            "Rotting oranges / multi-source BFS",
        ],
        "complexity": {"time": "O(V + E)", "space": "O(V)"},
        "template": {
            "python": """from collections import deque

def bfs(graph, start):
    visited = {start}
    queue = deque([start])
    distance = {start: 0}
    while queue:
        node = queue.popleft()
        for neighbor in graph[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                distance[neighbor] = distance[node] + 1
                queue.append(neighbor)
    return distance

# Grid BFS template
def grid_bfs(grid, sr, sc):
    rows, cols = len(grid), len(grid[0])
    queue = deque([(sr, sc)])
    visited = {(sr, sc)}
    steps = 0
    while queue:
        for _ in range(len(queue)):
            r, c = queue.popleft()
            for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]:
                nr, nc = r+dr, c+dc
                if 0<=nr<rows and 0<=nc<cols and (nr,nc) not in visited:
                    visited.add((nr,nc))
                    queue.append((nr,nc))
        steps += 1
    return steps""",
        },
        "key_insight": "Use a `visited` set to avoid re-enqueuing nodes. Process by levels with a nested loop when you need step count.",
        "examples": ["Number of Islands", "Word Ladder", "Rotting Oranges", "Binary Tree Level Order Traversal"],
        "visualization_type": "graph",
    },
    "dfs": {
        "name": "DFS / Backtracking",
        "emoji": "🌲",
        "category": "Graph / Tree",
        "description": "Explore as deep as possible before backtracking. Foundation of recursion on trees and combinatorial search.",
        "when_to_use": [
            "Tree path problems",
            "Generate permutations / combinations / subsets",
            "Solve constraint satisfaction (Sudoku, N-Queens)",
            "Detect cycles in graphs",
            "Connected components",
        ],
        "complexity": {"time": "O(V + E) for graphs; O(b^d) for backtracking", "space": "O(depth)"},
        "template": {
            "python": """# Graph DFS
def dfs(graph, node, visited=None):
    if visited is None:
        visited = set()
    visited.add(node)
    for neighbor in graph[node]:
        if neighbor not in visited:
            dfs(graph, neighbor, visited)
    return visited

# Backtracking template
def backtrack(path, choices):
    if is_solution(path):
        results.append(path[:])
        return
    for choice in choices:
        if is_valid(choice, path):
            path.append(choice)
            backtrack(path, next_choices(choices, choice))
            path.pop()  # undo""",
        },
        "key_insight": "The 'undo' (pop) after the recursive call is what makes backtracking work — it restores state before trying the next option.",
        "examples": ["Word Search", "N-Queens", "Permutations", "Combination Sum", "Pacific Atlantic Water Flow"],
        "visualization_type": "graph",
    },
    "dynamic_programming": {
        "name": "Dynamic Programming",
        "emoji": "🧮",
        "category": "DP",
        "description": "Break a problem into overlapping subproblems and cache results to avoid recomputation.",
        "when_to_use": [
            "Optimization (maximize/minimize something)",
            "Counting (number of ways)",
            "Decision problems (can we achieve X?)",
            "Substrings/subsequences (LCS, LIS, edit distance)",
            "Knapsack-style selection problems",
        ],
        "complexity": {"time": "O(n²) or O(n·m) typically", "space": "O(n) with optimization"},
        "template": {
            "python": """# Top-down (memoization)
from functools import lru_cache

@lru_cache(maxsize=None)
def dp(i, ...):
    if base_case:
        return 0
    return min/max(dp(i-1, ...) + cost, ...)

# Bottom-up (tabulation)
def dp_bottom_up(nums):
    n = len(nums)
    dp = [0] * (n + 1)
    dp[0] = base_value
    for i in range(1, n + 1):
        dp[i] = max(dp[i-1], dp[i-2] + nums[i-1])  # example: house robber
    return dp[n]""",
        },
        "key_insight": "Define dp[i] clearly. Write the recurrence. Identify the base case. Then decide top-down vs bottom-up.",
        "examples": ["Climbing Stairs", "House Robber", "Longest Common Subsequence", "0/1 Knapsack", "Coin Change"],
        "visualization_type": "none",
    },
    "heap": {
        "name": "Heap / Priority Queue",
        "emoji": "⛰️",
        "category": "Data Structure",
        "description": "Efficiently maintain the k largest/smallest elements or always extract the min/max in O(log n).",
        "when_to_use": [
            "K closest points / K largest elements",
            "Merge K sorted lists",
            "Find median from data stream",
            "Task scheduling with priorities",
            "Dijkstra's algorithm",
        ],
        "complexity": {"time": "O(n log k)", "space": "O(k)"},
        "template": {
            "python": """import heapq

# Min-heap (default in Python)
heap = []
heapq.heappush(heap, val)
top = heapq.heappop(heap)

# Max-heap: negate values
heapq.heappush(heap, -val)
top = -heapq.heappop(heap)

# K largest elements
def k_largest(nums, k):
    return heapq.nlargest(k, nums)

# K smallest elements
def k_smallest(nums, k):
    return heapq.nsmallest(k, nums)""",
        },
        "key_insight": "Python's `heapq` is a min-heap. Negate values for max-heap. Keep heap size ≤ k to stay O(n log k).",
        "examples": ["Kth Largest Element", "Merge K Sorted Lists", "Find Median from Data Stream", "Top K Frequent"],
        "visualization_type": "none",
    },
    "prefix_sum": {
        "name": "Prefix Sum",
        "emoji": "➕",
        "category": "Array",
        "description": "Precompute cumulative sums to answer range sum queries in O(1).",
        "when_to_use": [
            "Range sum queries",
            "Subarray sum equals k",
            "Number of subarrays with given property",
            "2D range sum queries",
        ],
        "complexity": {"time": "O(n) preprocess, O(1) query", "space": "O(n)"},
        "template": {
            "python": """# 1D prefix sum
def build_prefix(nums):
    prefix = [0] * (len(nums) + 1)
    for i, n in enumerate(nums):
        prefix[i+1] = prefix[i] + n
    return prefix

def range_sum(prefix, l, r):  # inclusive
    return prefix[r+1] - prefix[l]""",
        },
        "key_insight": "prefix[r+1] - prefix[l] gives sum of nums[l..r] in O(1) after O(n) preprocessing.",
        "examples": ["Range Sum Query", "Subarray Sum Equals K", "Product of Array Except Self"],
        "visualization_type": "array",
    },
    "union_find": {
        "name": "Union-Find (Disjoint Set)",
        "emoji": "🔗",
        "category": "Graph",
        "description": "Efficiently track connected components and merge them in near-O(1) per operation.",
        "when_to_use": [
            "Number of connected components",
            "Detect cycle in undirected graph",
            "Kruskal's MST",
            "Redundant connection",
            "Accounts merge",
        ],
        "complexity": {"time": "O(α(n)) per operation ≈ O(1)", "space": "O(n)"},
        "template": {
            "python": """class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x):
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])  # path compression
        return self.parent[x]

    def union(self, x, y):
        px, py = self.find(x), self.find(y)
        if px == py:
            return False
        if self.rank[px] < self.rank[py]:
            px, py = py, px
        self.parent[py] = px
        if self.rank[px] == self.rank[py]:
            self.rank[px] += 1
        self.components -= 1
        return True""",
        },
        "key_insight": "Path compression + union by rank keeps tree height near-constant. Track component count by decrementing on each successful union.",
        "examples": ["Number of Connected Components", "Redundant Connection", "Accounts Merge", "Number of Islands II"],
        "visualization_type": "graph",
    },
    "trie": {
        "name": "Trie (Prefix Tree)",
        "emoji": "🌳",
        "category": "Data Structure",
        "description": "A tree where each path from root to node represents a prefix, enabling O(L) string operations.",
        "when_to_use": [
            "Autocomplete / word search",
            "Longest common prefix",
            "Word dictionary with wildcard",
            "Maximum XOR of two numbers",
        ],
        "complexity": {"time": "O(L) insert/search where L = word length", "space": "O(n·L)"},
        "template": {
            "python": """class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False

class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word):
        node = self.root
        for ch in word:
            if ch not in node.children:
                node.children[ch] = TrieNode()
            node = node.children[ch]
        node.is_end = True

    def search(self, word):
        node = self.root
        for ch in word:
            if ch not in node.children:
                return False
            node = node.children[ch]
        return node.is_end

    def starts_with(self, prefix):
        node = self.root
        for ch in prefix:
            if ch not in node.children:
                return False
            node = node.children[ch]
        return True""",
        },
        "key_insight": "Each node is a dictionary of children. Mark `is_end=True` on the last character of an inserted word.",
        "examples": ["Implement Trie", "Word Search II", "Design Add and Search Words", "Replace Words"],
        "visualization_type": "tree",
    },
    "intervals": {
        "name": "Intervals / Sweep Line",
        "emoji": "📏",
        "category": "Array",
        "description": "Sort intervals by start time, then merge or process them by sweeping left to right.",
        "when_to_use": [
            "Merge overlapping intervals",
            "Insert interval",
            "Meeting rooms (can attend all?)",
            "Minimum number of meeting rooms",
        ],
        "complexity": {"time": "O(n log n)", "space": "O(n)"},
        "template": {
            "python": """# Merge intervals
def merge(intervals):
    intervals.sort(key=lambda x: x[0])
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged""",
        },
        "key_insight": "Sort by start time first. Two intervals overlap when start2 <= end1. Update the end to max(end1, end2).",
        "examples": ["Merge Intervals", "Insert Interval", "Non-overlapping Intervals", "Meeting Rooms II"],
        "visualization_type": "array",
    },
    "fast_slow_pointers": {
        "name": "Fast & Slow Pointers",
        "emoji": "🐢🐇",
        "category": "Linked List",
        "description": "Two pointers at different speeds to detect cycles or find the middle of a linked list.",
        "when_to_use": [
            "Detect cycle in linked list",
            "Find cycle start",
            "Find middle of linked list",
            "Happy number",
        ],
        "complexity": {"time": "O(n)", "space": "O(1)"},
        "template": {
            "python": """def has_cycle(head):
    slow = fast = head
    while fast and fast.next:
        slow = slow.next
        fast = fast.next.next
        if slow is fast:
            return True
    return False

def find_middle(head):
    slow = fast = head
    while fast and fast.next:
        slow = slow.next
        fast = fast.next.next
    return slow  # middle node""",
        },
        "key_insight": "Fast pointer moves 2x speed. When they meet inside a cycle, the meeting point is equidistant from the cycle start as the head is.",
        "examples": ["Linked List Cycle", "Linked List Cycle II", "Middle of the Linked List", "Happy Number"],
        "visualization_type": "linked_list",
    },
}
