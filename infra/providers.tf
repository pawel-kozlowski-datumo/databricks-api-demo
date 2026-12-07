# Wszystkie providery uwierzytelniają się Twoim loginem z `az login`.
# Nie ma tu żadnych sekretów – to samo podejście warto pokazać na prezentacji.

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

# Poziom KONTA Databricks (account console): service principale, przypisania do workspace'ów,
# polityki federacyjne OIDC. Wymaga, żebyś był account adminem
# (pierwszym account adminem zostaje Global Admin tenanta Entra ID, który zaloguje się
# na https://accounts.azuredatabricks.net).
provider "databricks" {
  alias      = "account"
  host       = "https://accounts.azuredatabricks.net"
  account_id = var.databricks_account_id
  auth_type  = "azure-cli"
  # Jawny tenant: bez tego provider zgaduje "common", co nie działa m.in. dla kont Microsoft (np. gmail).
  azure_tenant_id = data.azurerm_client_config.current.tenant_id
}

# Poziom WORKSPACE'u: uprawnienia w Unity Catalog.
provider "databricks" {
  alias           = "workspace"
  host            = "https://${azurerm_databricks_workspace.this.workspace_url}"
  auth_type       = "azure-cli"
  azure_tenant_id = data.azurerm_client_config.current.tenant_id
}

# Tenant Entra ID z bieżącego `az login`.
data "azurerm_client_config" "current" {}
