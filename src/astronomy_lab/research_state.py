"""Read the checked-in research state; never execute tasks or grant permissions."""
import json
from pathlib import Path


def ready_tasks(state):
    if state.get("schema_version") != 1:
        raise ValueError("Unsupported state schema")
    tasks = state["tasks"]
    by_id = {task["id"]: task for task in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("Duplicate task ID")
    for task in tasks:
        if task["status"] not in {"done", "implemented", "ready", "planned", "blocked"}:
            raise ValueError("Unknown task status")
        if any(dep not in by_id for dep in task["depends_on"]):
            raise ValueError("Unknown dependency")
    visiting = set()
    visited = set()

    def visit(task_id):
        if task_id in visiting:
            raise ValueError("Cyclic dependencies")
        if task_id in visited:
            return
        visiting.add(task_id)
        for dep in by_id[task_id]["depends_on"]:
            visit(dep)
        visiting.remove(task_id)
        visited.add(task_id)

    for task_id in by_id:
        visit(task_id)
    return [task for task in tasks if task["status"] == "ready"
            and all(by_id[dep]["status"] == "done" for dep in task["depends_on"])]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("state", type=Path)
    args = parser.parse_args()
    print(json.dumps(ready_tasks(json.loads(args.state.read_text())), indent=2))
