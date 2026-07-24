PYTHON ?= python3

.PHONY: context check archive quick full test

context:
	$(PYTHON) scripts/context.py "$(TASK)"

check:
	$(PYTHON) scripts/memory_check.py

archive:
	$(PYTHON) scripts/archive_task.py

quick:
	$(PYTHON) scripts/verify.py --profile quick

full:
	$(PYTHON) scripts/verify.py --profile full

test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'
