NoticeType = Literal["password", "dispute", "lock", "unclear"]
ACCOUNT_PATTERN = r"^HAL-\d{8}$"

class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class LetterFieldsV1_0(_Strict):
    """halcyon.letter_fields 1.0.0: what the first design handed on."""
    contract: Literal["halcyon.letter_fields"] = "halcyon.letter_fields"
    version: Literal["1.0.0"] = "1.0.0"
    case_id: str
    account_ref: str = Field(pattern=ACCOUNT_PATTERN,
        description="Halcyon account as HAL- followed by the 8 digits "
                    "the customer wrote, spaces removed")
    customer_name: str
    notice_type: NoticeType = Field(description="password: ... dispute: ... "
                                                "lock: ... unclear: ...")
    letter_date: dt.date
    amount_disputed_pence: Optional[int] = None
    evidence_quote: str
