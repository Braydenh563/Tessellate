"""The search models the app offers: every built-in and Ollama choice, one table.

Moved out of `embedmodels.py` whole (LEDGER 2900, a pure move, as `extras_table.py`
was); `embedmodels` imports the names back. Data only.
"""

from __future__ import annotations

from dataclasses import dataclass

from tessellate.core import bundled


@dataclass(frozen=True)
class OnnxBuild:
    """Where a model's ONNX files are and how fastembed reads them.

    `source` is the Hub repo the files come from (fastembed's own export,
    `Qdrant/...`, for most of the catalogue); `model_file` and `extra_files`
    are what a snapshot must hold besides its tokenizer and config. `pooling`
    is empty for a model fastembed knows by name, else how the loader
    registers it ("CLS", "MEAN"), with `dim` its width.

    `revision` and `sha256` pin a catalogue build (L-world-class-320, T23):
    the commit it is fetched at and each weight file's sha256 (the Hub's LFS
    oid, read 2026-11-21). A typed repo has neither: it is fetched at `main`."""

    source: str
    model_file: str = "onnx/model.onnx"
    extra_files: tuple[str, ...] = ()
    pooling: str = ""
    dim: int = 0
    revision: str = ""
    sha256: tuple[tuple[str, str], ...] = ()


#: The small files every snapshot is fetched with: fastembed reads the
#: tokenizer from these, and a Pooling config says how a typed model pools.
CONFIG_FILES = ("config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "1_Pooling/config.json")


@dataclass(frozen=True)
class EmbedModel:
    """One embedding model, and the honest description of the trade."""

    #: Stable id used by the API. Never a repo id from the client.
    id: str
    #: The HuggingFace repo. Only ever read from this file.
    repo: str
    label: str
    #: What choosing it buys, in the user's terms.
    about: str
    #: Rough download size, so nobody starts one by accident on a phone tether.
    size: str
    #: True for the one the app loads unless told otherwise.
    default: bool = False
    #: INBOX 700's facts, shown on the row: parameters, languages, how much
    #: text one vector reads, and the licence as its repository states it
    #: (each read from the Hub's own metadata, 2026-10-06).
    params: str = ""
    languages: str = "English"
    context: str = "512 tokens"
    licence: str = ""
    #: One line: who should pick it.
    best_for: str = ""
    #: Whether the app may fetch and switch to it in one press. Only for a
    #: licence that allows it (Apache-2.0, MIT) **and** a model that loads
    #: without running code from its repository; anything else links to
    #: `terms_url` and says why.
    one_press: bool = True
    terms_url: str = ""
    why_not: str = ""
    #: Put in front of every text this model embeds. The E5 family and
    #: nomic were trained with one; without it their matches are measurably
    #: worse. One prefix for notes and questions alike: the app embeds both
    #: through one call, and the symmetric form is the one E5's card names
    #: for similarity between texts of the same kind.
    prefix: str = ""
    #: The ONNX build fastembed runs (`build_for`); None for a typed repo,
    #: whose files are read from its own snapshot.
    onnx: OnnxBuild | None = None


def _bundled_build(pin_id: str, model_file: str) -> OnnxBuild:
    """The build of a model that comes with the app, from the one pins file."""
    pin = bundled.pins()[pin_id]
    return OnnxBuild(pin.source, model_file, revision=pin.revision, sha256=((model_file, pin.file(model_file).sha256),))


#: The allowlist, and the catalogue Settings, Models offers (INBOX 700, the
#: owner: "add more embedding model options ... research the best ones
#: available today"). Each entry answers a different question: the sane
#: default, very little disk, long notes, many languages, the best matches a
#: laptop can run. Ordered small to large so the list reads as a trade.
EMBED_MODELS: tuple[EmbedModel, ...] = (
    EmbedModel(
        id="minilm",
        repo="sentence-transformers/all-MiniLM-L6-v2",
        label="MiniLM L6 (English)",
        about="Smaller and quicker, and a little blunter about what counts as "
        "similar. The one to keep on a machine that is short of disk.",
        size="~90 MB",
        params="22M",
        context="256 tokens",
        licence="Apache-2.0",
        best_for="An old or small machine: the fastest here, a little less precise.",
        onnx=OnnxBuild(
            "Qdrant/all-MiniLM-L6-v2-onnx",
            "model.onnx",
            revision="d13954661f83248295ba75c1ed411eef3b7b936e",
            sha256=(("model.onnx", "bbd7b466f6d58e646fdc2bd5fd67b2f5e93c0b687011bd4548c420f7bd46f0c5"),),
        ),
    ),
    EmbedModel(
        id="bge-small",
        repo="BAAI/bge-small-en-v1.5",
        label="BGE Small (English)",
        about="The default. Fast enough to embed a note as you save it, and "
        "good enough that searching by meaning beats searching by keyword.",
        size="~67 MB",
        default=True,
        params="33M",
        licence="MIT",
        best_for="Most notebooks in English: quick on any laptop, good matches.",
        onnx=_bundled_build("bge-small", "model_optimized.onnx"),
    ),
    EmbedModel(
        id="me5-small",
        repo="intfloat/multilingual-e5-small",
        label="Multilingual E5 Small",
        about="About a hundred languages in a small model, so notes in "
        "several languages find each other.",
        size="~470 MB",
        params="118M",
        languages="About 100 languages",
        licence="MIT",
        best_for="Notes in more than one language on an ordinary laptop.",
        prefix="query: ",
        onnx=OnnxBuild(
            "intfloat/multilingual-e5-small",
            pooling="MEAN",
            dim=384,
            revision="614241f622f53c4eeff9890bdc4f31cfecc418b3",
            sha256=(("onnx/model.onnx", "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665"),),
        ),
    ),
    EmbedModel(
        id="bge-base",
        repo="BAAI/bge-base-en-v1.5",
        label="BGE Base (English)",
        about="Noticeably better matches on long notes, at roughly three times "
        "the size and about twice the time to embed one.",
        size="~220 MB",
        params="110M",
        licence="MIT",
        best_for="English notes when better matches are worth a slower save.",
        onnx=OnnxBuild(
            "Qdrant/bge-base-en-v1.5-onnx-Q",
            "model_optimized.onnx",
            revision="199291fdd1aa89faf9c20b722dc72ad5e17aa0d0",
            sha256=(("model_optimized.onnx", "4e556722bc4f65716c544c8a931f1e90fb3f866e5741fd93a96f051d673339c7"),),
        ),
    ),
    EmbedModel(
        id="nomic-v1.5",
        repo="nomic-ai/nomic-embed-text-v1.5",
        label="Nomic Embed Text v1.5 (English)",
        about="Reads up to 8,000 tokens at once, so a long note is one vector "
        "of the whole rather than of its start.",
        size="~550 MB",
        params="137M",
        context="8,192 tokens",
        licence="Apache-2.0",
        best_for="Long notes and documents in English.",
        one_press=False,
        terms_url="https://huggingface.co/nomic-ai/nomic-embed-text-v1.5",
        why_not="Not offered built in yet. The same model is nomic-embed-text in Ollama.",
        prefix="search_query: ",
        onnx=OnnxBuild(
            "nomic-ai/nomic-embed-text-v1.5",
            revision="e9b6763023c676ca8431644204f50c2b100d9aab",
            sha256=(("onnx/model.onnx", "147d5aa88c2101237358e17796cf3a227cead1ec304ec34b465bb08e9d952965"),),
        ),
    ),
    EmbedModel(
        id="qwen3-0.6b",
        repo="Qwen/Qwen3-Embedding-0.6B",
        label="Qwen3 Embedding 0.6B",
        about="The best matches here on the public benchmarks, in over a "
        "hundred languages, at the cost of memory and a slower save.",
        size="~2.4 GB",
        params="596M",
        languages="Over 100 languages",
        context="32,768 tokens",
        licence="Apache-2.0",
        best_for="The best matches, with 8 GB of memory or more to spare.",
        onnx=OnnxBuild(
            "Qdrant/Qwen3-Embedding-0.6B-onnx",
            extra_files=("onnx/model.onnx_data",),
            revision="af95f2c416ffe9379369ad64f9113e865db6112c",
            sha256=(
                ("onnx/model.onnx", "754d6ba1c7a323d7b3af0d85b8268f8b716b0cd362ce73295e0f71d3dd831639"),
                ("onnx/model.onnx_data", "15d02a315e3b95296700c73d72a436e79facf4e17d919345bed730e98433bcb4"),
            ),
        ),
    ),
    EmbedModel(
        id="bge-m3",
        repo="BAAI/bge-m3",
        label="BGE M3 (multilingual)",
        about="A large multilingual model that reads long notes whole.",
        size="~2.3 GB",
        params="568M",
        languages="Over 100 languages",
        context="8,192 tokens",
        licence="MIT",
        best_for="Long notes in many languages on a well-equipped machine.",
        onnx=OnnxBuild(
            "BAAI/bge-m3",
            extra_files=("onnx/model.onnx_data", "onnx/Constant_7_attr__value"),
            pooling="CLS",
            dim=1024,
            revision="5617a9f61b028005a4858fdac845db406aefb181",
            sha256=(
                ("onnx/model.onnx", "f84251230831afb359ab26d9fd37d5936d4d9bb5d1d5410e66442f630f24435b"),
                ("onnx/model.onnx_data", "1eebfb28493f67bba03ce0ef64bfdc7fc5a3bd9d7493f818bb1d78cd798416b4"),
                ("onnx/Constant_7_attr__value", "cdf16f72c5d07b36484056e601ed9687f78477e5d85cee85a34f2406b7fb5906"),
            ),
        ),
    ),
    EmbedModel(
        id="embeddinggemma",
        repo="google/embeddinggemma-300m",
        label="EmbeddingGemma 300M",
        about="Google's small multilingual model, strong for its size.",
        size="~1.2 GB",
        params="303M",
        languages="Over 100 languages",
        context="2,048 tokens",
        licence="Gemma terms",
        best_for="Multilingual notes, once you have accepted Google's terms.",
        one_press=False,
        terms_url="https://ai.google.dev/gemma/terms",
        why_not="Under Google's Gemma terms, not an open licence: accept them on the Hub first, then use embeddinggemma in Ollama.",
        onnx=OnnxBuild(
            "onnx-community/embeddinggemma-300m-ONNX",
            extra_files=("onnx/model.onnx_data",),
            revision="5090578d9565bb06545b4552f76e6bc2c93e4a66",
            sha256=(
                ("onnx/model.onnx", "ea91fd315a7c152d427d231746f0f811a1ac93beaba656abfdf2b24e091265e4"),
                ("onnx/model.onnx_data", "ef835ae565d8695236652475903078e8ed794c7c35faf1164d78ec3238e8a88d"),
            ),
        ),
    ),
)

EMBED_MODELS_BY_ID = {model.id: model for model in EMBED_MODELS}
EMBED_MODELS_BY_REPO = {model.repo: model for model in EMBED_MODELS}
DEFAULT_REPO = next(model.repo for model in EMBED_MODELS if model.default)


@dataclass(frozen=True)
class OllamaEmbedModel:
    """An embedding model Ollama serves, by its Ollama name."""

    name: str
    label: str
    size: str
    languages: str
    context: str
    licence: str
    best_for: str
    one_press: bool = True
    terms_url: str = ""
    why_not: str = ""


#: Through Ollama: the model lives in Ollama, so Tessellate stays near 100 MB
#: of memory. Licences are the upstream repositories' (read on the Hub,
#: 2026-10-06); sizes are Ollama's library pages'.
OLLAMA_EMBED_MODELS: tuple[OllamaEmbedModel, ...] = (
    OllamaEmbedModel(
        "granite-embedding", "Granite Embedding 30M", "~63 MB", "English", "512 tokens",
        "Apache-2.0", "The smallest here: a quick English index with Ollama.",
    ),
    OllamaEmbedModel(
        "nomic-embed-text", "Nomic Embed Text", "~274 MB", "English", "8,192 tokens",
        "Apache-2.0", "Long English notes, and the usual Ollama choice.",
    ),
    OllamaEmbedModel(
        "qwen3-embedding:0.6b", "Qwen3 Embedding 0.6B", "~639 MB", "Over 100 languages",
        "32,768 tokens", "Apache-2.0", "The best matches through Ollama on a laptop.",
    ),
    OllamaEmbedModel(
        "mxbai-embed-large", "mxbai Embed Large", "~670 MB", "English", "512 tokens",
        "Apache-2.0", "Precise English matches on short notes.",
    ),
    OllamaEmbedModel(
        "bge-m3", "BGE M3", "~1.2 GB", "Over 100 languages", "8,192 tokens",
        "MIT", "Long notes in many languages.",
    ),
    OllamaEmbedModel(
        "snowflake-arctic-embed2", "Snowflake Arctic Embed 2", "~1.2 GB", "About 75 languages",
        "8,192 tokens", "Apache-2.0", "Multilingual search with long context.",
    ),
    OllamaEmbedModel(
        "embeddinggemma", "EmbeddingGemma", "~622 MB", "Over 100 languages", "2,048 tokens",
        "Gemma terms", "Multilingual notes, once you have accepted Google's terms.",
        one_press=False,
        terms_url="https://ai.google.dev/gemma/terms",
        why_not="Under Google's Gemma terms, not an open licence: read them, then pull it in Ollama and pick it below.",
    ),
)

OLLAMA_EMBED_MODELS_BY_NAME = {model.name: model for model in OLLAMA_EMBED_MODELS}
