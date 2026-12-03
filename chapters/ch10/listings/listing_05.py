Need = Literal["none", "large_print", "braille", "audio", "third_party"]

class LetterFieldsV1_1(LetterFieldsV1_0):
    """halcyon.letter_fields 1.1.0: adds accessibility_need
    (additive, defaulted, backward compatible)."""
    version: Literal["1.1.0"] = "1.1.0"
    accessibility_need: Need = Field(default="none",
        description="how the customer asks to be written to: large_print, "
                    "braille, audio (recording or phone), third_party (copy "
                    "someone holding power of attorney), or none")
