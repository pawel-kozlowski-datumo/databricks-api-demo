variable "subscription_id" {
  description = "ID subskrypcji Azure (az account show --query id -o tsv)."
  type        = string
}

variable "databricks_account_id" {
  description = <<-EOT
    ID konta Databricks – widoczne w https://accounts.azuredatabricks.net (menu użytkownika w prawym górnym rogu).
    Konto powstaje razem z pierwszym workspace'em, dlatego w pierwszym kroku (apply -target na workspace)
    może zostać puste.
  EOT
  type        = string
  default     = ""
}

variable "project_name" {
  description = "Prefiks nazw zasobów. Małe litery, cyfry i myślniki."
  type        = string
  default     = "dbx-api-demo"
}

variable "location" {
  description = "Region Azure. Musi wspierać serverless compute (np. westeurope, northeurope, swedencentral)."
  type        = string
  default     = "westeurope"
}

variable "databricks_sku" {
  description = "premium (wymagane dla Unity Catalog i serverless) albo trial (Premium z darmowymi DBU przez 14 dni)."
  type        = string
  default     = "premium"

  validation {
    condition     = contains(["premium", "trial"], var.databricks_sku)
    error_message = "Użyj 'premium' albo 'trial' – tier standard nie ma Unity Catalog ani serverless."
  }
}

variable "catalog_name" {
  description = <<-EOT
    Katalog Unity Catalog, w którym bundle utworzy schematy dev/prod.
    Puste = katalog workspace'u, który Databricks tworzy automatycznie
    (nazwa workspace'u z '-' zamienionymi na '_'). Sprawdź w Catalog Explorer.
  EOT
  type        = string
  default     = ""
}

variable "github_owner" {
  description = "Właściciel repo na GitHubie (login użytkownika lub nazwa organizacji)."
  type        = string
}

variable "github_repo" {
  description = "Nazwa repozytorium na GitHubie."
  type        = string
}

variable "github_owner_id" {
  description = <<-EOT
    Numeryczne ID właściciela repo. Wymagane dla repozytoriów utworzonych po 15.07.2026,
    bo GitHub wystawia dla nich claim `sub` w formacie niezmiennym (z ID).
    Pobierz: gh api repos/OWNER/REPO --jq .owner.id
    Zostaw puste, jeśli workflow `oidc-debug` pokaże `sub` bez znaków '@'.
  EOT
  type        = string
  default     = ""
}

variable "github_repo_id" {
  description = "Numeryczne ID repo. Pobierz: gh api repos/OWNER/REPO --jq .id"
  type        = string
  default     = ""
}

variable "environments" {
  description = "Środowiska = GitHub Environments = targety bundle'a. Każde dostaje osobny service principal."
  type        = set(string)
  default     = ["dev", "prod"]
}

variable "tags" {
  description = "Tagi zasobów Azure."
  type        = map(string)
  default = {
    purpose = "databricks-api-demo"
  }
}
