# Databricks API: repozytorium demo (Wine Quality 🍷)

Demo do prezentacji „Przegląd API udostępnianego przez Databricks: development i pipeline'y CI/CD”.

Repo pokazuje, że Terraform, Declarative Automation Bundles (dawniej Asset Bundles), CLI i SDK
to tylko różne warstwy nad tym samym REST API. Pokazuje też, jak zbudować pipeline CI/CD
bez żadnych sekretów: GitHub Actions loguje się do Databricks tokenem OIDC (workload identity federation).

## Dane

**Wine Quality** (UCI Machine Learning Repository; Cortez et al., 2009; licencja CC BY 4.0).
To pomiary fizykochemiczne portugalskich win Vinho Verde, czerwonych i białych:
kwasowość, cukier resztkowy, siarczyny, pH, alkohol itd. Każde wino ma ocenę ekspertów w skali 0–10.
Są to dwa pliki CSV z separatorem `;`, kolumny mają spacje w nazwach, a część pomiarów się powtarza.
Dzięki temu dane dobrze nadają się do pokazania bronze → silver.

## Pipeline

```
 UCI zip ──(Files API: databricks fs cp)──► Volume  <catalog>.wine_<env>.raw/wine_quality/*.csv
                                                    │
 bronze_wine            surowe stringi, nazwy kolumn w snake_case, wine_type, source_file, ingested_at
   │
 silver_wine            typy, deduplikacja, reguły jakości, quality_label (poor/average/good)
 silver_wine_quarantine wiersze łamiące reguły + lista złamanych reguł (failed_rules)
   │
 gold_quality_by_type   profil chemiczny dla każdej oceny: czerwone vs białe
 gold_alcohol_bands     czy mocniejsze wino dostaje lepsze oceny? (śr. ocena, odsetek „good”)
   │
 quality_checks         kwarantanna ≤ max_quarantine_ratio, oba typy win, gold niepuste
```

## Struktura

```
infra/                    Terraform: workspace Azure Databricks, service principale (dev/prod),
                          polityki federacyjne OIDC dla GitHuba, uprawnienia w Unity Catalog
databricks.yml            definicja bundle'a (targety dev i prod)
resources/                schemat + volume UC, job wine-quality-pipeline (4 taski na serverless)
src/                      notebooki 01–04 (cienka warstwa) + pakiet wine_pipeline (logika, testowalna)
tests/                    testy jednostkowe na lokalnym Sparku
scripts/upload_wine_data.sh   pobranie danych z UCI i upload do Volume przez Files API
scripts/api_examples/     to samo przez REST (curl), SDK i CLI – do części „API w developmencie”
.github/workflows/        ci.yml (PR -> dev), cd.yml (main -> prod), oidc-debug.yml
```

## Przepływ CI/CD

```
PR do main ──► unit tests ──► bundle validate/deploy -t dev ──► upload danych ──► bundle run (test integracyjny)
                                   │  OIDC: environment "dev" ──► SP sp-…-deploy-dev
merge do main ──► unit tests ──► [akceptacja] ──► bundle deploy -t prod ──► upload danych
                                   │  OIDC: environment "prod" ──► SP sp-…-deploy-prod
```

---

## Konfiguracja krok po kroku

### 0. Narzędzia lokalnie

Azure CLI, Terraform ≥ 1.6, Databricks CLI (aktualna wersja), GitHub CLI (`gh`), jq, unzip,
Python 3.12 i Java 17 (tylko do lokalnych testów).

### 1. Azure

1. Załóż konto Azure. **Uwaga:** tier `trial` workspace'u Databricks (14 dni darmowych DBU) nie działa
   na subskrypcji typu *Free Trial*. Trzeba ją przełączyć na pay-as-you-go. Tier `premium` na
   subskrypcji pay-as-you-go działa zawsze.
2. **Od razu ustaw budżet z alertem** (Cost Management → Budgets), np. 20–30 USD.
3. Zaloguj się i zarejestruj providera:
   ```bash
   az login
   az account show --query id -o tsv          # -> subscription_id
   az provider register --namespace Microsoft.Databricks
   ```

### 2. Repozytorium GitHub

```bash
gh repo create databricks-api-demo --private --source . --push
gh api repos/<OWNER>/databricks-api-demo --jq '.owner.id, .id'   # -> github_owner_id, github_repo_id
```

Repozytoria utworzone po 15.07.2026 dostają od GitHuba claim `sub` w formacie niezmiennym
(`repo:owner@ID/repo@ID:environment:dev`). Dlatego podaj oba ID w tfvars. Jeśli coś nie zagra,
krok 6 pokaże prawdziwą wartość.

### 3. Terraform – faza 1: sam workspace

Konto Databricks (account console) powstaje razem z pierwszym workspace'em, więc najpierw tylko on:

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars    # uzupełnij subscription_id i dane GitHuba
terraform init
terraform apply -target=azurerm_databricks_workspace.this
```

Potem wejdź na **https://accounts.azuredatabricks.net** tym samym kontem (jako Global Admin tenanta
zostajesz pierwszym account adminem). Skopiuj **Account ID** (menu użytkownika, prawy górny róg)
do `databricks_account_id` w `terraform.tfvars`.

### 4. Terraform – faza 2: service principale, OIDC, uprawnienia

```bash
terraform apply
terraform output
```

### 5. GitHub Environments i zmienne

```bash
terraform output -raw github_setup_commands | bash
```

Powstaną environments `dev` i `prod` ze zmiennymi `DATABRICKS_HOST` i `DATABRICKS_CLIENT_ID`.
To zmienne, a nie sekrety, bo ID aplikacji SP nie jest poufne.
W **Settings → Environments → prod** włącz *Required reviewers* (ręczna akceptacja deployu na prod).

### 6. Sprawdź OIDC

**Actions → OIDC debug → Run workflow** (dla `dev`, potem dla `prod`).
Wartość `sub` musi być **identyczna** z `terraform output federation_policy_subjects`.
Jeśli się różni, popraw `github_owner_id`/`github_repo_id` (albo je wyczyść) i zrób `terraform apply`.

### 7. Bundle i dane

W `databricks.yml` wpisz `workspace.host` (output `workspace_url`) i `variables.catalog.default`
(output `catalog_name`, sprawdź w Catalog Explorer, czy taki katalog istnieje). Potem lokalnie:

```bash
databricks auth login --host <workspace_url>
databricks bundle validate
databricks bundle deploy -t dev                 # schemat, volume, job
bash scripts/upload_wine_data.sh dev            # CSV -> Volume przez Files API
databricks bundle run wine_quality_pipeline -t dev
```

Jeśli nie chcesz, żeby CI za każdym razem pobierało dane z UCI, wrzuć oba CSV do `data/wine_quality/`
i scommituj (licencja CC BY 4.0 na to pozwala, wystarczy zachować atrybucję). Skrypt użyje ich zamiast pobierania.

### 8. CI/CD

```bash
git checkout -b feature/test
# dowolna zmiana, np. nowa reguła w QUALITY_RULES (src/wine_pipeline/transformations.py)
git commit -am "test CI" && git push -u origin feature/test
gh pr create --fill          # -> CI: testy + deploy dev + dane + run joba
gh pr merge --squash         # -> CD: testy + (akceptacja) + deploy prod
```

---

## Scenariusz demo na żywo (~10–12 min)

1. **API „na gołym” HTTP**: `scripts/api_examples/01_rest_api.sh`. Token OAuth, Jobs API i Files API (pliki w Volume).
2. **CLI i SDK**: `03_cli.sh` i `02_sdk.py`. Te same endpointy, ale auth, paginacja i oczekiwanie na run są już obsłużone.
3. **Bundle**: `databricks.yml` + `resources/`. Schemat, volume i job to kod. Po `bundle deploy -t dev` pokazujesz job w UI.
4. **CI/CD na zielono**: PR z nową tabelą gold albo nową regułą. Run CI, merge, akceptacja prod.
5. **CI/CD na czerwono** (zawsze robi wrażenie):
   - *testy jednostkowe*: zepsuta logika, np. zmiana progu `GOOD_WINE_THRESHOLD` bez aktualizacji testu.
     Do Databricks nic nie trafia.
   - *data quality*: zaostrzona reguła, np. `"alcohol_in_range": "alcohol > 0 AND alcohol < 12"`.
     Wiele win trafia do kwarantanny, task `quality_checks` pada, a PR jest czerwony.
     W `silver_wine_quarantine` widać, które wina i dlaczego.
6. **Bezpieczeństwo**: w repo i w GitHubie nie ma żadnego sekretu. Pokazujesz politykę federacyjną w Terraformie.

Infrastrukturę (kroki 1–7) przygotuj przed prezentacją. Stawianie workspace'u na żywo trwa kilka minut.

Na koniec ciekawostka dla sali: `SELECT * FROM <catalog>.wine_prod.gold_alcohol_bands`.

---

## Rozwiązywanie problemów

| Objaw | Co sprawdzić |
|---|---|
| Nie da się zalogować do account console kontem Microsoft (outlook/hotmail) | Utwórz w Entra ID natywnego użytkownika `...@<tenant>.onmicrosoft.com`, nadaj mu rolę Global Administrator i używaj go do `az login` oraz account console. |
| `databricks_service_principal` żąda `application_id` | Stara wersja providera: `terraform init -upgrade`. |
| CI: błąd wymiany tokenu / `invalid subject` | Krok 6: `sub` z oidc-debug ≠ subject w polityce. |
| Grant na katalog: `catalog does not exist` | Ustaw `catalog_name` w tfvars na faktyczną nazwę z Catalog Explorer. |
| `PERMISSION_DENIED` przy deployu bundle'a przez SP | Na czas demo zmień w `main.tf` uprawnienia `USER` → `ADMIN` (`databricks_mws_permission_assignment`). |
| `upload_wine_data.sh`: pusta/`null` ścieżka Volume | Ustaw ją ręcznie: `VOLUME_PATH=/Volumes/<catalog>/<schema>/raw bash scripts/upload_wine_data.sh dev`. |
| `upload_wine_data.sh`: UCI nie odpowiada | Wrzuć CSV do `data/wine_quality/` (krok 7). |
| Serverless niedostępny na świeżym koncie | Tymczasowo dodaj do joba `job_clusters` z małym węzłem (np. `Standard_D4ds_v5`, 1 worker) i `job_cluster_key` w taskach. |

## Sprzątanie

```bash
databricks bundle destroy -t dev
databricks bundle destroy -t prod    # jako SP prod albo admin
cd infra && terraform destroy
```
