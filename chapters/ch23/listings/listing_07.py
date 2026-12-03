tracing_on = not (instance == self.old)
if tracing_on:
    PROP.inject(attrs)                       # library tracing on: context in the message
if self.fix and "traceparent" not in attrs:
    PROP.inject(attrs)                       # the fix: the application injects it
...
ctx = PROP.extract(attrs) if "traceparent" in attrs else otctx.Context()
