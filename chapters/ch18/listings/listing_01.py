from fractions import Fraction

def pcm_bytes_per_frame(rate_hz, milliseconds, channels=1, bits=16):
    samples = Fraction(rate_hz * milliseconds, 1000)
    if samples.denominator != 1 or bits % 8:
        raise ValueError('frame does not contain an integral sample count')
    return int(samples) * channels * (bits // 8)

assert pcm_bytes_per_frame(16000, 20) == 640
assert pcm_bytes_per_frame(24000, 20) == 960
