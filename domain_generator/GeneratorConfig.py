from pathlib import Path
from typing import Union

import yaml
from pydantic import BaseModel, ConfigDict, Field

CONFIG_PATH: Path = Path(__file__).with_name("config.yaml")  #: Default settings file of the domain generator


class GeneratorConfig(BaseModel):
    """
        Settings of the domain generator (*domain_generator/config.yaml*), used for all generated, created and edited
        domains. The decimal places of the profiles are given by the domain request (*RequestModel.decimals*).
    """
    model_config = ConfigDict(extra="forbid")

    metric_decimals: int = Field(4, ge=1, le=8, description="Decimal places of the domain information (e.g., "
                                                            "opposition, balance score) in specs.json and the catalog.")
    bid_space_dpi: int = Field(200, ge=50, le=600, description="Resolution (DPI) of the bid space image.")
    bid_space_quality: int = Field(90, ge=1, le=95, description="JPEG quality of the bid space image.")


def load_generator_config(path: Union[None, str, Path] = None) -> GeneratorConfig:
    """
        Load the settings of the domain generator. A missing file or setting takes its default value.

        :param path: Settings file (YAML). *Default*: *domain_generator/config.yaml*
        :return: Settings
    """
    path = CONFIG_PATH if path is None else Path(path)

    if not path.exists():
        return GeneratorConfig()

    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    return GeneratorConfig(**data)


CONFIG: GeneratorConfig = load_generator_config()  #: Settings of the domain generator, loaded once
