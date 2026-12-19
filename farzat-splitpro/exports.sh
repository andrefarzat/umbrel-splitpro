# Sourced by the Umbrel lifecycle. Separate, stable per-install secrets.
export APP_FARZAT_SPLITPRO_POSTGRES_PASSWORD="$(derive_entropy "${app_entropy_identifier}-postgres-password")"
export APP_FARZAT_SPLITPRO_NEXTAUTH_SECRET="$(derive_entropy "${app_entropy_identifier}-nextauth-secret")"
