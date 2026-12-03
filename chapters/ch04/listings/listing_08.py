def decide(p: Perimeter, req: dict) -> dict:
    svc = req["service"]
    src_in = req.get("source_project") in p.projects
    tgt_in = req["target_project"] in p.projects
    if svc not in SUPPORTED:                       # 1. never reaches a perimeter
        if req.get("via") == "restricted_vip":
            return {"decision": "DENY", "reason": "SERVICE_NOT_ON_RESTRICTED_VIP", "evaluated": False}
        return {"decision": "ALLOW", "reason": "SILENT: service not supported by VPC-SC", "evaluated": False}
    if src_in and tgt_in:                          # 2. same perimeter
        return {"decision": "ALLOW", "reason": "inside the same perimeter", "evaluated": True}
    if tgt_in:                                     # 3. ingress
        if set(req.get("access_levels", [])) & set(p.access_levels):
            return {"decision": "ALLOW", "reason": "access level", "evaluated": True}
        for r in p.ingress:
            if r.matches(req, "ingress"):
                return {"decision": "ALLOW", "reason": "ingress rule: " + r.title, "evaluated": True}
        return {"decision": "DENY", "reason": "NO_MATCHING_ACCESS_LEVEL" if not req.get("source_project")
                else "RESOURCES_NOT_IN_SAME_SERVICE_PERIMETER", "evaluated": True}
    for r in p.egress:                             # 4. egress
        if r.matches(req, "egress"):
            return {"decision": "ALLOW", "reason": "egress rule: " + r.title, "evaluated": True}
    return {"decision": "DENY", "reason": "RESOURCES_NOT_IN_SAME_SERVICE_PERIMETER", "evaluated": True}
