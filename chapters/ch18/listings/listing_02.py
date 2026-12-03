from gcplab_ext.voice.gateway import Gateway, Chunk

gateway = Gateway('synthetic-call', max_buffer_ms=100)
old = gateway.begin_response()
assert gateway.enqueue(Chunk(old, 0, 20))
gateway.interrupt()
assert not gateway.enqueue(Chunk(old, 1, 20))
assert gateway.play() is None
new = gateway.begin_response()
assert gateway.enqueue(Chunk(new, 0, 20))
assert gateway.play().generation == new
