POLICY = {
    "letter-reader": {
        "models": {"gemini-3.1-flash-lite@global", "claude-sonnet-4-6@anthropic"},
        "tools": {}, "agents": set()},
    "halcyon-spine": {
        "models": set(),
        "tools": {"halcyon-cases": {"get_case": "cases.read", "add_case_note": "cases.note"}},
        "agents": {"letter-chooser-strict": "letters.choose", "case-linker": "cases.link"}},
    "noc-loop-agent": {
        "models": {"gemini-3.1-flash-lite@global"}, "tools": {}, "agents": set()},
}
CASE_BUDGET_USD = {"default": 0.02, "noc-loop-agent": 0.003}
ADMITTED_AGENTS = {"letter-chooser-strict", "case-linker"}
