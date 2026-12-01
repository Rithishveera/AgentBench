# Add a task

Each task is a directory under a suite's `tasks/` directory:

```text
simulation/suites/coding/
  suite.yaml
  tasks/my-task/
    task.yaml
    fixture/       # only these files are sent to agents
    hidden/        # private validator tests
    reference/
      solution.patch
```

1. Give the task a stable ID and increment `version` if its specification or
   fixture/hidden contents change.
2. Write a concise prompt, bounded `limits`, validator type/configuration, and
   `editable_globs` in `task.yaml`.
3. Add a visible fixture that explains the public API without revealing hidden
   assertions. Put grading tests in `hidden/`; add `reference/solution.patch`
   for QA.
4. Check the suite with:

   ```sh
   make qa-tasks
   ```

   This command applies every reference patch and verifies the empty patch fails
   inside the validation sandbox. It needs Docker and the Docker socket proxy.
   The no-Docker schema/load checks are included in `make check`.

The API computes a canonical task digest from the task metadata and fixture /
hidden tree. A changed digest at an unchanged task version is rejected during
suite sync. See [docs/architecture.md](docs/architecture.md) for the trust
boundaries around task content.
