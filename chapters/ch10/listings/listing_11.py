ENV = Environment(undefined=StrictUndefined, autoescape=False,
                  keep_trailing_newline=True)

def render(d: dict, **values) -> str:
    return ENV.from_string(d["template"]).render(**values)
