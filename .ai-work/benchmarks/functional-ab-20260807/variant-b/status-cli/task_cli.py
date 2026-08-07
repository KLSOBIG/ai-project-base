import argparse


TASKS = [
    {"id": "T1", "status": "open"},
    {"id": "T2", "status": "done"},
    {"id": "T3", "status": "open"},
]


def list_tasks():
    return TASKS


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--status")
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--page-size", type=int, default=len(TASKS))
    args = parser.parse_args(argv)
    tasks = list_tasks()
    if args.status is not None:
        tasks = [task for task in tasks if task["status"] == args.status]
    start = (args.page - 1) * args.page_size
    for task in tasks[start : start + args.page_size]:
        print(f"{task['id']} {task['status']}")
