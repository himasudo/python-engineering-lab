"""A small original investigation specimen, not a course assignment solution."""
from importlib.resources import files
from packaging.specifiers import SpecifierSet

def accepts(version: str, constraint: str) -> bool:
    return version in SpecifierSet(constraint)

def message() -> str:
    return files(__package__).joinpath('message.txt').read_text().strip()
