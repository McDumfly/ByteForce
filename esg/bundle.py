import json
import re
import unicodedata
from pathlib import PurePosixPath
from zipfile import ZipFile

from .formatum import COMPANIES


MAX_EXPANDED_BYTES = 160 * 1024 * 1024
MAX_DOCUMENT_BYTES = 32 * 1024 * 1024
MAX_ENTRIES = 2500
DOCUMENT_SUFFIXES = {".json", ".xlsx", ".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}


class BundleError(ValueError):
    """A felhasználó által javítható bemeneti hiba."""


def _simple_name(text):
    decomposed = unicodedata.normalize("NFKD", text).casefold()
    return "".join(char for char in decomposed if char.isalnum())


def _company_id(path, metadata):
    code = str(metadata.get("azonosito", "")).zfill(2)
    if code in COMPANIES:
        return code
    name = _simple_name(metadata["cegnev"])
    for code, official_name in COMPANIES.items():
        if name == _simple_name(official_name):
            return code
    if match := re.match(r"^(0[1-4])(?:[_ -]|$)", path.parent.name):
        return match.group(1)
    raise BundleError(f"Nem található versenyazonosító ehhez a céghez: {metadata['cegnev']}.")


class Bundle:
    def __init__(self, archive: ZipFile):
        self.archive = archive
        self.entries = self._index()
        self.companies = {}
        self.references = {}
        for path in self.entries:
            if path.name.casefold() == "00_cegadatok.json" and "fejlesztesi_referencia" not in path.parts:
                metadata = self._json(path)
                name = metadata.get("cegnev")
                if not isinstance(name, str) or not name.strip():
                    raise BundleError(f"Hiányzó cégnév a fájlban: {path.name}.")
                code = _company_id(path, metadata)
                if code in self.companies:
                    raise BundleError(f"A csomagban több {code} azonosítójú cég található.")
                self.companies[code] = (path.parent, metadata)
            if "fejlesztesi_referencia" in path.parts and path.name.endswith("_referencia.json"):
                if match := re.match(r"^(0[1-3])_", path.name):
                    self.references[match.group(1)] = path
        if not self.companies:
            raise BundleError("A ZIP-ben nem található a céget azonosító 00_cegadatok.json fájl.")

    def _index(self):
        entries = {}
        file_list = self.archive.infolist()
        if len(file_list) > MAX_ENTRIES or sum(item.file_size for item in file_list) > MAX_EXPANDED_BYTES:
            raise BundleError("A ZIP-ben túl sok vagy túl nagy fájl található.")
        for item in file_list:
            if item.is_dir():
                continue
            path = PurePosixPath(item.filename.replace("\\", "/"))
            if not path.parts or path.is_absolute() or ".." in path.parts or ":" in path.parts[0]:
                raise BundleError("A ZIP egyik fájlneve érvénytelen.")
            if path in entries:
                raise BundleError(f"Ismétlődő fájl a ZIP-ben: {path.name}.")
            if item.file_size > MAX_DOCUMENT_BYTES:
                raise BundleError(f"A ZIP egyik fájlja túllépi a mérethatárt: {path.name}.")
            if item.flag_bits & 1:
                raise BundleError("A ZIP titkosított fájlt tartalmaz. Válassz jelszó nélküli csomagot.")
            entries[path] = item
        return entries

    def _json(self, path):
        try:
            data = json.loads(self.archive.read(self.entries[path]).decode("utf-8-sig"))
        except (UnicodeError, json.JSONDecodeError):
            raise BundleError(f"Hibás JSON-fájl a ZIP-ben: {path.name}.") from None
        if not isinstance(data, dict):
            raise BundleError(f"A ZIP-ben lévő JSON formátuma érvénytelen: {path.name}.")
        return data

    def company_details(self, code):
        _, metadata = self.companies[code]
        return {
            "id": code, "name": metadata["cegnev"], "year": metadata.get("targyev"),
            "has_reference": code in self.references,
        }

    def read_company(self, code):
        if code not in self.companies:
            raise BundleError("A választott cég nem található a csomagban.")
        directory, metadata = self.companies[code]
        documents = {}
        for path, entry in self.entries.items():
            if not path.is_relative_to(directory) or path.suffix.casefold() not in DOCUMENT_SUFFIXES:
                continue
            relative = path.relative_to(directory)
            if len(relative.parts) > 1 and relative.parts[0] in {
                "fejlesztesi_referencia", "tamogato_anyagok", "kimeneti_formatum",
            }:
                continue
            documents[relative.as_posix()] = self.archive.read(entry)
        return metadata, documents

    def read_reference(self, code):
        path = self.references.get(code)
        return self._json(path) if path is not None else None
