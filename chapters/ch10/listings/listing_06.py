class _View(BaseModel):
    model_config = ConfigDict(extra="ignore")
    contract: Literal["halcyon.letter_fields"]
    version: str

    @field_validator("version")
    @classmethod
    def major_1(cls, v):
        if not v.startswith("1."):
            raise ValueError(f"unsupported major version {v}")
        return v

class CaseLinkerView(_View):
    case_id: str
    account_ref: str = Field(pattern=ACCOUNT_PATTERN)
