"""Tokenizers and chunkers. Decisions D1 (tokenizer) and D2 (chunking) live here."""
import re
import unicodedata
from pathlib import Path

import yaml

BN_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# Python's \w does not match Bangla vowel signs (া ি ে ...), so r"\w+" cuts
# "পরীক্ষার" into "পর", "ক", "ষ", "র". Add the whole Bangla block explicitly.
WORD = re.compile(r"[\w\u0980-\u09FF]+")
# A heading is a numbered line: "1. General" or "১. সাধারণ"
HEADING = re.compile(r"^[0-9০-৯]+\.\s+\S", re.MULTILINE)

# A course code typed without a space: cse4115
COURSE_CODE = re.compile(r"\b([a-z]{3,4})(\d{3,4})\b")
GLOSSARY_FILE = Path(__file__).resolve().parent.parent / "data" / "glossary.yaml"

# Longest first, so "গুলোর" is tried before "র".
BN_SUFFIXES = sorted([unicodedata.normalize("NFC", x) for x in ["গুলো", "গুলি", "গুলোর", "দের", "রা", "ের", "য়ের", "কে", "তে", "য়", "র", "এ", "টি", "টা"]],
                     key=len, reverse=True)


def tok_split(text):
    """Baseline: lowercase, split on whitespace. Punctuation stays glued on ("15,")."""
    return text.lower().split()


def tok_words(text):
    """Word characters only, Bangla digits mapped to ASCII (১৫ -> 15)."""
    return WORD.findall(unicodedata.normalize("NFC", text.lower()).translate(BN_TO_ASCII))


def tok_stem(text):
    """tok_words plus a crude Bangla suffix stripper (পরীক্ষার -> পরীক্ষা)."""
    out = []
    for w in tok_words(text):
        for s in BN_SUFFIXES:
            if w.endswith(s) and len(w) - len(s) >= 2:
                w = w[: -len(s)]
                break
        out.append(w)
    return out


def tok_ngrams(text, n=3):
    """tok_words plus character n-grams of each word, so partial matches still score."""
    out = []
    for w in tok_words(text):
        out.append(w)
        padded = f"#{w}#"
        out.extend(padded[i:i + n] for i in range(len(padded) - n + 1))
    return out


def load_glossary(path=GLOSSARY_FILE):
    """{word: main word} for every word in the list, with and without its Bangla ending."""
    with open(path, encoding="utf-8") as f:
        groups = yaml.safe_load(f)
    glossary = {}
    for main, others in groups.items():
        for word in [main, *others]:
            glossary[tok_words(word)[0]] = main
            glossary.setdefault(tok_stem(word)[0], main)
    return glossary


GLOSSARY = load_glossary()


def tok_bilingual(text):
    """tok_stem, then one shared word per idea: ফি, ফির, fees -> fee. Also splits cse4115 into cse 4115."""
    out = []
    for word in tok_words(COURSE_CODE.sub(r"\1 \2", text.lower())):
        stem = tok_stem(word)[0]
        out.append(next((GLOSSARY[w] for w in (word, stem, word.removesuffix("ে")) if w in GLOSSARY), stem))
    return out


TOKENIZERS = {"split": tok_split, "words": tok_words, "stem": tok_stem, "ngrams": tok_ngrams, "bilingual": tok_bilingual}


def chunk_whole(notice, size):
    return [notice["text"]]


def chunk_heading(notice, size):
    """One chunk per numbered section."""
    text = notice["text"]
    starts = [m.start() for m in HEADING.finditer(text)] or [0]
    if starts[0] != 0:
        starts.insert(0, 0)
    bounds = starts + [len(text)]
    return [text[a:b].strip() for a, b in zip(bounds, bounds[1:]) if text[a:b].strip()]


def chunk_fixed(notice, size):
    """Fixed windows of `size` words, ignoring structure."""
    words = notice["text"].split()
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)] or [""]


CHUNKERS = {"whole": chunk_whole, "heading": chunk_heading, "fixed": chunk_fixed}


def make_chunks(notices, cfg):
    """Return a list of {doc_id, text, notice} chunks. add_title prepends title and date to every chunk."""
    chunker = CHUNKERS[cfg["chunker"]]
    chunks = []
    for n in notices:
        for i, body in enumerate(chunker(n, cfg.get("chunk_size", 80))):
            text = f"{n['title']} ({n['published']})\n{body}" if cfg.get("add_title") else body
            chunks.append({"doc_id": n["doc_id"], "chunk": i, "text": text, "notice": n})
    return chunks
