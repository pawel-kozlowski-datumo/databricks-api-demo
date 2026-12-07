locals {
  # Format claimu `sub` w tokenie OIDC z GitHub Actions:
  #  - stare repo:  repo:OWNER/REPO:environment:ENV
  #  - nowe repo (od 15.07.2026, format niezmienny): repo:OWNER@OWNER_ID/REPO@REPO_ID:environment:ENV
  github_repo_subject = (
    var.github_owner_id != "" && var.github_repo_id != ""
    ? "repo:${var.github_owner}@${var.github_owner_id}/${var.github_repo}@${var.github_repo_id}"
    : "repo:${var.github_owner}/${var.github_repo}"
  )

  catalog_name = (
    var.catalog_name != ""
    ? var.catalog_name
    : replace(azurerm_databricks_workspace.this.name, "-", "_")
  )
}

# ---------------------------------------------------------------------------
# Azure: resource group + workspace Databricks
# ---------------------------------------------------------------------------

resource "azurerm_resource_group" "this" {
  name     = "rg-${var.project_name}"
  location = var.location
  tags     = var.tags
}

resource "azurerm_databricks_workspace" "this" {
  name                        = "dbw-${var.project_name}"
  resource_group_name         = azurerm_resource_group.this.name
  location                    = azurerm_resource_group.this.location
  sku                         = var.databricks_sku
  managed_resource_group_name = "rg-${var.project_name}-managed"
  tags                        = var.tags
}

# ---------------------------------------------------------------------------
# Konto Databricks: osobny service principal na każde środowisko
# (dev nie może nic zepsuć na prod i odwrotnie)
# ---------------------------------------------------------------------------

resource "databricks_service_principal" "deploy" {
  provider     = databricks.account
  for_each     = var.environments
  display_name = "sp-${var.project_name}-deploy-${each.key}"
  # Bez application_id => service principal zarządzany przez Databricks
  # (nie potrzebujemy rejestracji aplikacji w Entra ID ani sekretu).
}

# Dodanie SP do workspace'u (identity federation). USER wystarczy do deployu bundle'a
# przy uprawnieniach UC nadanych niżej – zasada najmniejszych uprawnień.
resource "databricks_mws_permission_assignment" "deploy" {
  provider     = databricks.account
  for_each     = var.environments
  workspace_id = azurerm_databricks_workspace.this.workspace_id
  principal_id = databricks_service_principal.deploy[each.key].id
  permissions  = ["USER"]
}

# Workload identity federation: GitHub Actions z danego repo i danego GitHub Environment
# może wymienić swój krótkotrwały token OIDC na token Databricks tego SP.
# Żadnych PAT-ów ani client secretów w GitHubie.
resource "databricks_service_principal_federation_policy" "github" {
  provider             = databricks.account
  for_each             = var.environments
  service_principal_id = tonumber(databricks_service_principal.deploy[each.key].id)
  policy_id            = "github-actions-${each.key}"
  description          = "GitHub Actions: ${var.github_owner}/${var.github_repo}, environment ${each.key}"

    oidc_policy = {
    issuer  = "https://token.actions.githubusercontent.com"
    subject = "${local.github_repo_subject}:environment:${each.key}"
    audiences = [
      "https://${azurerm_databricks_workspace.this.workspace_url}/oidc/v1/token",
      var.databricks_account_id,
    ]
  }
}

# ---------------------------------------------------------------------------
# Unity Catalog: SP może używać katalogu i tworzyć w nim schematy
# (schematy dev/prod tworzy już sam bundle). databricks_grant jest addytywny –
# nie nadpisuje innych uprawnień do katalogu.
# ---------------------------------------------------------------------------

resource "databricks_grant" "catalog" {
  provider   = databricks.workspace
  for_each   = var.environments
  catalog    = local.catalog_name
  principal  = databricks_service_principal.deploy[each.key].application_id
  privileges = ["USE_CATALOG", "CREATE_SCHEMA"]

  depends_on = [databricks_mws_permission_assignment.deploy]
}
