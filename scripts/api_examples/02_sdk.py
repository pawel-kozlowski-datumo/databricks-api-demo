"""Databricks SDK for Python: to samo API, ale z typami, paginacją, retry i auth z pudełka.

Uruchomienie:
    pip install databricks-sdk
    databricks auth login --host $DATABRICKS_HOST
    python scripts/api_examples/02_sdk.py [fragment-nazwy-joba]
"""

import sys

from databricks.sdk import WorkspaceClient

# Konfiguracja auth jest ujednolicona: env (DATABRICKS_HOST, DATABRICKS_AUTH_TYPE...),
# profil z ~/.databrickscfg albo OIDC w GitHub Actions – kod się nie zmienia.
w = WorkspaceClient()

me = w.current_user.me()
print(f"Zalogowany jako: {me.user_name}")

pattern = sys.argv[1] if len(sys.argv) > 1 else "wine-quality-pipeline"

# Paginacja jest obsługiwana automatycznie przez iterator.
jobs = [j for j in w.jobs.list() if pattern in (j.settings.name or "")]
if not jobs:
    sys.exit(f"Nie znaleziono joba zawierającego '{pattern}'. Zrób najpierw `databricks bundle deploy`.")

job = jobs[0]
print(f"Uruchamiam job {job.settings.name} (id={job.job_id})...")

# run_now zwraca „waiter” – .result() blokuje do końca runu i rzuca wyjątkiem przy błędzie.
run = w.jobs.run_now(job_id=job.job_id).result()

print(f"Wynik: {run.state.result_state.value}")
print(f"Run w UI: {run.run_page_url}")
for task in run.tasks or []:
    print(f"  - {task.task_key}: {task.state.result_state.value if task.state.result_state else '?'}")
