from pydantic import Field

from api.schemas.common import Schema


class FolderPath(Schema):
    """
        **Folder**:
            A domain or result folder to open in the file manager.
    """
    path: str = Field(min_length=1, description="Path relative to the repository, e.g., 'domains/Human/domainHoliday'.")
