"""Pipeline configuration."""
from dataclasses import dataclass, field
from pathlib import Path

_BASE_DIR = Path(__file__).parent.parent


@dataclass
class Config:
    spacy_model: str = "en_core_web_sm"
    use_srl: bool = False
    jargon_path: Path = field(default_factory=lambda: _BASE_DIR / "data" / "uav_jargon.json")
    coref_enabled: bool = True
    max_split_depth: int = 2

    def __post_init__(self) -> None:
        self.jargon_path = Path(self.jargon_path)
