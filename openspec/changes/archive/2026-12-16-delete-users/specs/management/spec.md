# Spec Delta

## MODIFIED Requirements

### Requirement: MGMT-7 Browser-facing security
Browser-facing security SHALL follow [SEC-4](../security/spec.md): credentials-enabled CORS for exactly the configured
web origins, and an Origin/Referer check on cookie-authenticated mutations. Consent revocation
([AUTH-11](../auth/spec.md)), user deactivation ([AUTH-20](../auth/spec.md)) and user deletion
([AUTH-41](../auth/spec.md)) SHALL be exposed as routes (`DELETE /api/v1/users/{id}/consents/{consent_id}`,
`POST /api/v1/users/{id}:deactivate`, `DELETE /api/v1/users/{id}`).

#### Scenario: Cross-site mutation with an admin cookie
- **WHEN** an admin session cookie accompanies a `PUT` whose `Origin` is neither the gateway nor an allowlisted web
  origin
- **THEN** the response is 403

#### Scenario: Service key is not origin-checked
- **WHEN** a service-kind key performs a mutation without an `Origin` header
- **THEN** the request is processed normally
