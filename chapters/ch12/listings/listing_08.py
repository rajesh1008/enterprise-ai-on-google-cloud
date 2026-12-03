class CustomerStanding(BaseModel):
    account_ref: str = Field(pattern=r"^HAL-\d{8}$")
    customer_id: str
    status: Status            # active | dormant | frozen | deceased
    arrears: Arrears          # none | in_arrears | arrangement | unknown
    balance_pence: int
    as_of: dt.date
    vulnerable: bool
    source: str = "CUSTREC v3 (copybook 2019-04, ARR_IND Y/N, STATUS A/D/F/B)"
