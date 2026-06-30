"""Hand-crafted execution traces for FlowCode AI Phase 1.

Trace schema (consumed by frontend animation engine):

{
  "language": "python" | "cpp",
  "code": "...",
  "demo": "fibonacci",
  "steps": [
    {
      "line": 3,
      "scope": "main",
      "variables": [{"name": "x", "value": "5", "scope": "main", "kind": "primitive"}],
      "arrays": [{"name": "arr", "elements": [3,1,4,1,5], "highlights": [2,3], "swap": [2,3]}],
      "call_stack": [{"function": "main", "line": 3, "locals": {"x":"5"}}],
      "console": "...",
      "loop":  {"name": "i", "current": 1, "total": 5},
      "recursion_depth": 0,
      "pointers": [{"from": "p", "to_index": 2, "array": "arr"}],
      "note": "Compare arr[2] with arr[3]"
    }
  ]
}
"""
from typing import Dict, Any, List

DEMOS: Dict[str, Dict[str, Any]] = {
    "hello_world_py": {
        "language": "python",
        "title": "Hello World",
        "code": (
            "name = \"FlowCode\"\n"
            "greeting = \"Hello, \" + name + \"!\"\n"
            "print(greeting)\n"
        ),
        "steps": [
            {"line": 1, "variables": [{"name": "name", "value": "\"FlowCode\"", "scope": "global"}],
             "call_stack": [{"function": "<module>", "line": 1, "locals": {"name": "\"FlowCode\""}}],
             "console": "", "note": "Bind string literal to `name`."},
            {"line": 2,
             "variables": [{"name": "name", "value": "\"FlowCode\"", "scope": "global"},
                           {"name": "greeting", "value": "\"Hello, FlowCode!\"", "scope": "global"}],
             "call_stack": [{"function": "<module>", "line": 2,
                             "locals": {"name": "\"FlowCode\"", "greeting": "\"Hello, FlowCode!\""}}],
             "console": "", "note": "Concatenate three strings into `greeting`."},
            {"line": 3,
             "variables": [{"name": "name", "value": "\"FlowCode\"", "scope": "global"},
                           {"name": "greeting", "value": "\"Hello, FlowCode!\"", "scope": "global"}],
             "call_stack": [{"function": "print", "line": 3, "locals": {"obj": "\"Hello, FlowCode!\""}},
                            {"function": "<module>", "line": 3, "locals": {}}],
             "console": "Hello, FlowCode!\n", "note": "Call print(); pushes a frame, writes to stdout, then returns."},
        ],
    },

    "bubble_sort_py": {
        "language": "python",
        "title": "Bubble Sort",
        "code": (
            "arr = [5, 2, 4, 1, 3]\n"
            "n = len(arr)\n"
            "for i in range(n):\n"
            "    for j in range(0, n - i - 1):\n"
            "        if arr[j] > arr[j + 1]:\n"
            "            arr[j], arr[j + 1] = arr[j + 1], arr[j]\n"
            "print(arr)\n"
        ),
        "steps": _bubble_steps() if False else None,  # filled in below
    },

    "fibonacci_py": {
        "language": "python",
        "title": "Fibonacci (recursion)",
        "code": (
            "def fib(n):\n"
            "    if n < 2:\n"
            "        return n\n"
            "    return fib(n - 1) + fib(n - 2)\n"
            "\n"
            "print(fib(4))\n"
        ),
        "steps": None,
    },

    "two_sum_cpp": {
        "language": "cpp",
        "title": "Two Sum (C++)",
        "code": (
            "#include <vector>\n"
            "#include <unordered_map>\n"
            "using namespace std;\n"
            "\n"
            "vector<int> twoSum(vector<int>& nums, int target) {\n"
            "    unordered_map<int,int> seen;\n"
            "    for (int i = 0; i < nums.size(); ++i) {\n"
            "        int need = target - nums[i];\n"
            "        if (seen.count(need)) return {seen[need], i};\n"
            "        seen[nums[i]] = i;\n"
            "    }\n"
            "    return {};\n"
            "}\n"
        ),
        "steps": None,
    },
}


def _bubble_steps() -> List[Dict[str, Any]]:
    arr = [5, 2, 4, 1, 3]
    ids = list(range(len(arr)))  # stable identity per slot, travels with the value on swaps
    steps: List[Dict[str, Any]] = []
    n = len(arr)

    def _arr_payload(work_list, highlights=None, swap=None):
        return {
            "name": "arr",
            "elements": [{"id": ids[k], "value": work_list[k]} for k in range(len(work_list))],
            "highlights": highlights or [],
            **({"swap": swap} if swap else {}),
        }

    steps.append({
        "line": 1,
        "variables": [{"name": "arr", "value": str(arr), "scope": "global", "kind": "list"}],
        "arrays": [_arr_payload(arr)],
        "call_stack": [{"function": "<module>", "line": 1, "locals": {"arr": str(arr)}}],
        "console": "",
        "note": "Initialize input array.",
    })
    steps.append({
        "line": 2,
        "variables": [
            {"name": "arr", "value": str(arr), "scope": "global", "kind": "list"},
            {"name": "n", "value": str(n), "scope": "global"},
        ],
        "arrays": [_arr_payload(arr)],
        "call_stack": [{"function": "<module>", "line": 2, "locals": {"arr": str(arr), "n": str(n)}}],
        "console": "",
        "note": "Cache array length.",
    })

    work = list(arr)
    for i in range(n):
        steps.append({
            "line": 3,
            "variables": [
                {"name": "arr", "value": str(work), "scope": "global", "kind": "list"},
                {"name": "n", "value": str(n), "scope": "global"},
                {"name": "i", "value": str(i), "scope": "for_i", "kind": "loop"},
            ],
            "arrays": [_arr_payload(work)],
            "call_stack": [{"function": "<module>", "line": 3, "locals": {"i": str(i), "n": str(n)}}],
            "loop": {"name": "i", "current": i, "total": n},
            "console": "",
            "note": f"Outer pass i={i}.",
        })
        for j in range(0, n - i - 1):
            steps.append({
                "line": 4,
                "variables": [
                    {"name": "arr", "value": str(work), "scope": "global", "kind": "list"},
                    {"name": "i", "value": str(i), "scope": "for_i", "kind": "loop"},
                    {"name": "j", "value": str(j), "scope": "for_j", "kind": "loop"},
                ],
                "arrays": [_arr_payload(work, highlights=[j, j + 1])],
                "call_stack": [{"function": "<module>", "line": 4, "locals": {"i": str(i), "j": str(j)}}],
                "loop": {"name": "j", "current": j, "total": n - i - 1},
                "pointers": [{"name": "j", "array": "arr", "to_index": j},
                             {"name": "j+1", "array": "arr", "to_index": j + 1}],
                "note": f"Inner pass j={j}.",
            })
            steps.append({
                "line": 5,
                "variables": [
                    {"name": "arr", "value": str(work), "scope": "global", "kind": "list"},
                    {"name": "i", "value": str(i), "scope": "for_i"},
                    {"name": "j", "value": str(j), "scope": "for_j"},
                ],
                "arrays": [_arr_payload(work, highlights=[j, j + 1])],
                "call_stack": [{"function": "<module>", "line": 5, "locals": {"i": str(i), "j": str(j)}}],
                "pointers": [{"name": "j", "array": "arr", "to_index": j},
                             {"name": "j+1", "array": "arr", "to_index": j + 1}],
                "note": f"Compare arr[{j}]={work[j]} > arr[{j+1}]={work[j+1]}?",
            })
            if work[j] > work[j + 1]:
                work[j], work[j + 1] = work[j + 1], work[j]
                ids[j], ids[j + 1] = ids[j + 1], ids[j]
                steps.append({
                    "line": 6,
                    "variables": [
                        {"name": "arr", "value": str(work), "scope": "global", "kind": "list"},
                        {"name": "i", "value": str(i), "scope": "for_i"},
                        {"name": "j", "value": str(j), "scope": "for_j"},
                    ],
                    "arrays": [_arr_payload(work, highlights=[j, j + 1], swap=[j, j + 1])],
                    "call_stack": [{"function": "<module>", "line": 6, "locals": {"i": str(i), "j": str(j)}}],
                    "note": f"Swap indices {j} and {j+1}.",
                })
    steps.append({
        "line": 7,
        "variables": [{"name": "arr", "value": str(work), "scope": "global", "kind": "list"}],
        "arrays": [_arr_payload(work)],
        "call_stack": [{"function": "print", "line": 7, "locals": {"obj": str(work)}},
                       {"function": "<module>", "line": 7, "locals": {"arr": str(work)}}],
        "console": f"{work}\n",
        "note": "Print sorted array.",
    })
    return steps


def _fib_steps() -> List[Dict[str, Any]]:
    steps: List[Dict[str, Any]] = []
    stack: List[Dict[str, Any]] = [{"function": "<module>", "line": 6, "locals": {}}]

    def push(line: int, note: str, console: str = "", extra_vars=None):
        st_top = stack[-1]
        steps.append({
            "line": line,
            "variables": extra_vars or [],
            "call_stack": [dict(f) for f in reversed(stack)],
            "recursion_depth": max(0, sum(1 for f in stack if f["function"] == "fib")),
            "console": console,
            "note": note,
        })
        _ = st_top  # noqa

    def fib(n: int, depth: int = 0) -> int:
        stack.append({"function": "fib", "line": 1, "locals": {"n": str(n)}})
        push(1, f"Enter fib({n}). Recursion depth = {depth+1}.",
             extra_vars=[{"name": "n", "value": str(n), "scope": f"fib_{depth}"}])
        stack[-1]["line"] = 2
        push(2, f"Check base case: n < 2 -> {n < 2}",
             extra_vars=[{"name": "n", "value": str(n), "scope": f"fib_{depth}"}])
        if n < 2:
            stack[-1]["line"] = 3
            push(3, f"Base case hit. Return {n}.",
                 extra_vars=[{"name": "n", "value": str(n), "scope": f"fib_{depth}"}])
            stack.pop()
            return n
        stack[-1]["line"] = 4
        push(4, f"Recurse fib({n-1}) + fib({n-2}).",
             extra_vars=[{"name": "n", "value": str(n), "scope": f"fib_{depth}"}])
        a = fib(n - 1, depth + 1)
        b = fib(n - 2, depth + 1)
        stack[-1]["line"] = 4
        push(4, f"fib({n}) returns {a + b}.",
             extra_vars=[{"name": "n", "value": str(n), "scope": f"fib_{depth}"},
                         {"name": "result", "value": str(a + b), "scope": f"fib_{depth}"}])
        stack.pop()
        return a + b

    push(6, "Call print(fib(4)).")
    stack.append({"function": "print", "line": 6, "locals": {}})
    push(6, "print() frame pushed; awaits its argument.")
    result = fib(4)
    stack.pop()  # print frame
    steps.append({
        "line": 6,
        "variables": [],
        "call_stack": [dict(f) for f in reversed(stack)],
        "console": f"{result}\n",
        "note": f"print outputs {result}.",
        "recursion_depth": 0,
    })
    return steps


def _two_sum_steps() -> List[Dict[str, Any]]:
    nums = [2, 7, 11, 15]
    target = 9
    steps: List[Dict[str, Any]] = []
    steps.append({
        "line": 5, "variables": [
            {"name": "nums", "value": str(nums), "scope": "twoSum"},
            {"name": "target", "value": str(target), "scope": "twoSum"},
        ],
        "arrays": [{"name": "nums", "elements": list(nums), "highlights": []}],
        "call_stack": [{"function": "twoSum", "line": 5, "locals": {"target": str(target)}}],
        "note": "Enter twoSum(nums, target).",
    })
    seen: Dict[int, int] = {}
    steps.append({
        "line": 6, "variables": [
            {"name": "seen", "value": "{}", "scope": "twoSum", "kind": "map"},
        ],
        "arrays": [{"name": "nums", "elements": list(nums), "highlights": []}],
        "call_stack": [{"function": "twoSum", "line": 6, "locals": {"seen": "{}"}}],
        "note": "Declare hash map `seen`.",
    })
    for i, v in enumerate(nums):
        need = target - v
        steps.append({
            "line": 7,
            "variables": [
                {"name": "i", "value": str(i), "scope": "for_i", "kind": "loop"},
                {"name": "seen", "value": str(seen), "scope": "twoSum", "kind": "map"},
            ],
            "arrays": [{"name": "nums", "elements": list(nums), "highlights": [i]}],
            "loop": {"name": "i", "current": i, "total": len(nums)},
            "pointers": [{"name": "i", "array": "nums", "to_index": i}],
            "call_stack": [{"function": "twoSum", "line": 7, "locals": {"i": str(i)}}],
            "note": f"Iterate i={i}, nums[i]={v}.",
        })
        steps.append({
            "line": 8,
            "variables": [
                {"name": "i", "value": str(i), "scope": "for_i"},
                {"name": "need", "value": str(need), "scope": "for_i"},
                {"name": "seen", "value": str(seen), "scope": "twoSum"},
            ],
            "arrays": [{"name": "nums", "elements": list(nums), "highlights": [i]}],
            "call_stack": [{"function": "twoSum", "line": 8, "locals": {"need": str(need)}}],
            "note": f"need = target - nums[i] = {need}.",
        })
        if need in seen:
            steps.append({
                "line": 9,
                "variables": [
                    {"name": "seen", "value": str(seen), "scope": "twoSum"},
                    {"name": "result", "value": f"[{seen[need]}, {i}]", "scope": "twoSum"},
                ],
                "arrays": [{"name": "nums", "elements": list(nums), "highlights": [seen[need], i]}],
                "call_stack": [{"function": "twoSum", "line": 9, "locals": {}}],
                "console": f"[{seen[need]}, {i}]\n",
                "note": f"Found pair. Return [{seen[need]}, {i}].",
            })
            return steps
        seen[v] = i
        steps.append({
            "line": 10,
            "variables": [
                {"name": "seen", "value": str(seen), "scope": "twoSum"},
            ],
            "arrays": [{"name": "nums", "elements": list(nums), "highlights": [i]}],
            "call_stack": [{"function": "twoSum", "line": 10, "locals": {}}],
            "note": f"Store seen[{v}] = {i}.",
        })
    return steps


# Fill in lazy-built steps
DEMOS["bubble_sort_py"]["steps"] = _bubble_steps()
DEMOS["fibonacci_py"]["steps"] = _fib_steps()
DEMOS["two_sum_cpp"]["steps"] = _two_sum_steps()


def list_demo_traces():
    return [
        {"id": k, "title": v["title"], "language": v["language"], "code": v["code"], "steps": len(v["steps"])}
        for k, v in DEMOS.items()
    ]


def get_trace(demo: str, language: str, code: str):
    # If a known demo key is supplied, return that.
    if demo in DEMOS:
        return DEMOS[demo]
    # Auto-pick by language if user code unknown.
    if language == "cpp":
        return DEMOS["two_sum_cpp"]
    # default
    return DEMOS["bubble_sort_py"]
