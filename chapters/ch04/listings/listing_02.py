def _perms_mtls(self) -> dict:
    """testIamPermissions over mutual TLS, as Agent Identity's bound tokens expect."""
    from google.auth.transport.requests import AuthorizedSession
    creds, project = _creds()
    s = AuthorizedSession(creds)
    s.configure_mtls_channel()          # uses the certificate config the runtime provides
    host = ("cloudresourcemanager.mtls.googleapis.com" if s.is_mtls
            else "cloudresourcemanager.googleapis.com")
    r = s.post(f"https://{host}/v1/projects/{project}:testIamPermissions",
               json={"permissions": PERMS})
    held = set(r.json().get("permissions", [])) if r.status_code == 200 else set()
    return {"mtls_configured": bool(s.is_mtls), "host": host,
            "http": r.status_code, "held": {p: p in held for p in PERMS}}
