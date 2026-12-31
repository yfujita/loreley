"""Office 文書を読めない理由。文書の内容を含まない(R9)。"""


class OfficeError(Exception):
    pass


class EncryptedPackageError(OfficeError):
    pass


class ExpandedSizeExceededError(OfficeError):
    pass


class CorruptPackageError(OfficeError):
    pass
