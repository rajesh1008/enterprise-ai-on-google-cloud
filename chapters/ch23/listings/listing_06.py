attrs = {"case_id": cid}
PROP.inject(attrs)                      # traceparent into the message attributes
publisher.publish(topic, data, **attrs)
...
ctx = PROP.extract(message.attributes)  # on the subscriber, before the first span
with tracer.start_as_current_span("pubsub.deliver letters", context=ctx):
    ...
