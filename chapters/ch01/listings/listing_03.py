def check(d: pathlib.Path) -> list[dict]:
    doc = load(d)
    findings = []
    perims = resources(doc, "google_access_context_manager_service_perimeter")
    perim_text = json.dumps([b for _, b in perims])
    for name, body in resources(doc, "google_project"):
        if f"google_project.{name}" not in perim_text:
            findings.append({"id": "P1", "severity": "block",
                             "resource": f"google_project.{name}",
                             "detail": "project is not referenced by any service perimeter"})
    ...
    if "iam.disableServiceAccountKeyCreation" not in pol_text:
        findings.append({"id": "P3", "severity": "block", ...})
    if not resources(doc, "google_billing_budget"):
        findings.append({"id": "P4", "severity": "warn", ...})
    return findings
