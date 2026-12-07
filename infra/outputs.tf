output "workspace_url" {
  description = "Wklej do databricks.yml (workspace.host) i do zmiennej DATABRICKS_HOST w GitHubie."
  value       = "https://${azurerm_databricks_workspace.this.workspace_url}"
}

output "catalog_name" {
  description = "Wklej do databricks.yml (variables.catalog)."
  value       = local.catalog_name
}

output "service_principal_application_ids" {
  description = "DATABRICKS_CLIENT_ID dla każdego GitHub Environment."
  value       = { for env, sp in databricks_service_principal.deploy : env => sp.application_id }
}

output "federation_policy_subjects" {
  description = "Claim `sub`, którego oczekuje Databricks. Porównaj z wynikiem workflow oidc-debug."
  value       = { for env, p in databricks_service_principal_federation_policy.github : env => p.oidc_policy.subject }
}

output "github_setup_commands" {
  description = "Gotowe komendy gh: tworzą GitHub Environments i ustawiają w nich zmienne."
  value = join("\n", flatten([
    for env, sp in databricks_service_principal.deploy : [
      "gh api --method PUT repos/${var.github_owner}/${var.github_repo}/environments/${env}",
      "gh variable set DATABRICKS_HOST --env ${env} --repo ${var.github_owner}/${var.github_repo} --body https://${azurerm_databricks_workspace.this.workspace_url}",
      "gh variable set DATABRICKS_CLIENT_ID --env ${env} --repo ${var.github_owner}/${var.github_repo} --body ${sp.application_id}",
    ]
  ]))
}
