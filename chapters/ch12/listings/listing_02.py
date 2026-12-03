# gcplab/mcp_servers/servers.py (abridged): every tool call passes through _guard
def _guard(server, tool, ctx, args, fn):
    t0 = time.perf_counter()
    rec = dict(server=server, tool=tool, scope=SCOPES[tool], args_sha=audit.args_digest(args),
               case_id=args.get("case_id"), customer_id=args.get("customer_id"))
    try:
        who = _caller(ctx, server)          # verify the bearer token; audience must be this server
        rec.update(agent=who["act"], on_behalf_of=who["sub"])
        if SCOPES[tool] not in who["scp"]:
            raise Denied(f"scope {SCOPES[tool]} not granted")
        out = fn()
        rec.update(decision="allow", result_fields=sorted(out) if isinstance(out, dict) else None)
        return out
    except (Denied, PermissionError) as e:
        rec.update(decision="deny", reason=str(e))
        return {"error": "denied", "reason": str(e)}
    finally:
        rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        audit.write(**rec)                  # one record per call, allowed or denied
