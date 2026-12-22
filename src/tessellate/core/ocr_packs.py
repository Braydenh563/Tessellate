"""The languages RapidOCR reads beyond its own set, one optional download each. Data only.

The text model that comes with the app (or with the `rapidocr` package) reads English, the other
languages of Latin script, and Chinese. Each pack is another text model from the same project
(PaddlePaddle, Apache-2.0) at a pinned commit: `core/extras_model.py` turns the rows into Packages
entries, and `core/ocr_rapid.py` tries the packs that are on disk when a page reads badly. Nothing
here is fetched by a read. **To add a language:** take the commit and the two sizes from its
`PaddlePaddle/<model>_onnx` page on huggingface.co, `sha256sum` the two files, and add a row.
"""

from __future__ import annotations

from dataclasses import dataclass

LICENCE = "Apache-2.0"
#: What the two files are called on disk: the network, and its list of characters.
MODEL_FILE, CHARACTERS_FILE = "text.onnx", "text.yml"


@dataclass(frozen=True)
class Pack:
    key: str
    #: What the row is called, and the languages it reads as a person says them.
    name: str
    languages: str
    model: str
    revision: str
    #: (sha256, bytes) of the network, then of its character list.
    files: tuple[tuple[str, int], tuple[str, int]]
    #: The Tesseract codes for the same languages, so a language somebody saved there is known here.
    codes: tuple[str, ...]
    #: What it gets wrong, measured, in a sentence for its row in Packages.
    caveat: str = ""
    #: The model writes each line back to front.
    right_to_left: bool = False
    older: tuple[str, ...] = ()

    @property
    def id(self) -> str:
        return f"ocr-lang-{self.key}"

    @property
    def version(self) -> str:
        return f"{self.model}-{self.revision[:7]}"

    def url(self, path: str) -> str:
        return f"https://huggingface.co/PaddlePaddle/{self.model}_onnx/resolve/{self.revision}/{path}"


PACKS = (
    Pack("cyrillic", "Cyrillic", "Russian, Ukrainian, Bulgarian, Serbian and other languages in Cyrillic",
         "cyrillic_PP-OCRv5_mobile_rec", "2cef88145434beb8afa9dd82d77d799eb1ad7b29",
         (("5371ee1ddaa7983cc62d0818d99e982b6804638c85e4f960d59a574094e172e5", 8048799),
          ("5c76cc91fa98410178a09f498db10050d0ec1634a660053d3005ab7be581f501", 6991)),
         ("rus", "ukr", "bel", "bul", "srp", "mkd", "kaz", "kir", "mon", "tgk")),
    Pack("greek", "Greek", "Greek", "el_PP-OCRv5_mobile_rec", "8152b89d2ee0e1d4c92decab75fe75e5e3d836b6",
         (("2acf17fcaea2bc81b878e311e6263b8885f48bb03796f75f9f30ed3242bbaa6d", 7808735),
          ("17d85b2fe2d2f24cd4ab07bcbc33e0c126859b956ced36e281dc65e2d0c1f0bf", 3317)),
         ("ell",)),
    Pack("arabic", "Arabic", "Arabic, Persian and Urdu", "arabic_PP-OCRv5_mobile_rec",
         "14aaedcd75825982689ecf5cd64ab33ee083215a",
         (("799113ebf267fbe742deb99eb36e8d42c9ddc5291ceacf92add41b4d52a59110", 7998947),
          ("21368419e6c016c31db55d316d59e11c128e1913e6e6fe10287084710043d3a6", 6165)),
         ("ara", "fas", "urd", "uig"),
         caveat="It often leaves out a number written inside a line, so check dates and amounts.", right_to_left=True),
    Pack("japanese", "Japanese", "Japanese", "PP-OCRv6_small_rec", "b8f84f0b80c529de40b4fbb3544b84fa7233a513",
         (("5435fd747c9e0efe15a96d0b378d5bd157e9492ed8fd80edf08f30d02fa24634", 21159378),
          ("ab078671bb49f06228eadccd34f1bb501e157f7a047095ffb943ba81512c77d1", 150579)),
         ("jpn",)),
    Pack("korean", "Korean", "Korean", "korean_PP-OCRv5_mobile_rec", "5c6f574b8e2230adf4287b33e736d71b9fabd28e",
         (("92f0b7785e64fc9090106a241cf4c1eb97472824558272751b88a2a4476d3a08", 13418787),
          ("f757fa1c40e99edcf27e9cce879b93eb2a51fa46f5ef39095689b8c37dd75998", 96039)),
         ("kor",)),
    Pack("devanagari", "Devanagari", "Hindi, Marathi, Nepali and Sanskrit", "devanagari_PP-OCRv5_mobile_rec",
         "251aec19e36739540d35e2cc943f6aa7503b98e5",
         (("cb789212ce96c69d3e74728ae4309d179281d68cb3945d0616b67cafab41c986", 7912311),
          ("9bd172dd26440c8ce94d1cde5d5baea6aefdc7cf3c5c8492e0beedef656d4e54", 5027)),
         ("hin", "mar", "nep", "san")),
    Pack("thai", "Thai", "Thai", "th_PP-OCRv5_mobile_rec", "1d4adbbafb1034a2fd6618498575b81ea7b69f69",
         (("27618be66018f8598ac0a526a593f9f1cebf794e7eded93428e8fb016e537f5f", 7891015),
          ("f6ba7fefc38ca1ff398ddafa75d67d16e0b3757c4e6c833adffee98a981766c9", 4667)),
         ("tha",)),
    Pack("tamil", "Tamil", "Tamil", "ta_PP-OCRv5_mobile_rec", "0db89798af0d5218fad9ea7ace0557526e9077f1",
         (("c6d2b682d2a0ea4cb1fccdba295976f93fd439964d16cdc666cadef531accbee", 7885691),
          ("88a28f5a1bb30cabe38a0985cb5e6619fa4f0c7c78e57a08274674228c5219a6", 4579)),
         ("tam",)),
    Pack("telugu", "Telugu", "Telugu", "te_PP-OCRv5_mobile_rec", "f1197c83430241c58c64b0952b3a80366d04eeba",
         (("8238bfc46d4cffe720ed6706e3842802467343497428693ff2bfb4e6b3caa36b", 7898759),
          ("acebbe53f1831bf28ddfed75aedf58225d7aa5d09100c1d5a9140a2a53b137ce", 4795)),
         ("tel",)),
)
BY_KEY = {pack.key: pack for pack in PACKS}

#: What it reads with nothing added, as Settings, Help and the OCR workspace say it.
READS_BY_ITSELF = ("English", "most languages in Latin letters", "Chinese")
#: The Tesseract codes the model that comes with the app reads by itself. Measured against its own
#: character list: Vietnamese is Latin script and is not among them (six of its letters are missing).
READ_WITHOUT_A_PACK = frozenset({
    "eng", "deu", "fra", "spa", "ita", "por", "nld", "swe", "nor", "dan", "fin", "pol", "ces", "slk", "slv", "hrv",
    "hun", "ron", "tur", "isl", "est", "lav", "lit", "cat", "glg", "eus", "gle", "cym", "afr", "ind", "msa", "swa",
    "sqi", "lat", "chi_sim", "chi_tra",
})


#: The same facts as words, for Help: what reads with nothing added, and what can be.
READ_WITH_NOTHING_ADDED = ", ".join(READS_BY_ITSELF[:-1]) + " and " + READS_BY_ITSELF[-1]
PACK_NAMES = ", ".join(pack.name for pack in PACKS[:-1]) + " and " + PACKS[-1].name
_MB = sorted(round(sum(size for _digest, size in pack.files) / 1e6) for pack in PACKS)
PACK_SIZES = f"{_MB[0]} to {_MB[-1]} MB"


def reads(code: str, have: set[str]) -> bool:
    """Whether every language in a Tesseract code (`eng+rus`) can be read here, given the packs on disk."""
    known = READ_WITHOUT_A_PACK | {name for pack in PACKS if pack.key in have for name in pack.codes}
    return all(part in known for part in code.split("+"))
