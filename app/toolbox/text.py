"""Text tools — counting, cleaning, converting and extracting."""
import random
import re
from collections import Counter

from ..engine import format as f

WORD_RE = re.compile(r"[A-Za-z0-9'’]+")


def _input_text(inputs):
    return inputs.get("text") or ""


def _words(text):
    return WORD_RE.findall(text)


def _sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def _lines(text):
    return text.split("\n")


def _schema(slug, title, desc, keywords, default="", extra_inputs=None, highlights=None):
    return {
        "slug": slug, "engine": slug, "category": "text", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": highlights or [],
        "inputs": ([{"id": "text", "label": "Your text", "type": "textarea", "default": default,
                     "rows": 8, "placeholder": "Paste or type here…"}] + (extra_inputs or [])),
        "related": [], "content": {},
    }


def _out(label, text, stats=None):
    vm = {"summary": f.summary(label, "{} chars".format(len(text)), "", "INR", "text"),
          "output": {"label": label, "text": text}}
    if stats:
        vm["stats"] = stats
    return vm


# --------------------------------------------------------------------------- #
def word_counter(inputs, schema):
    text = _input_text(inputs)
    words = _words(text)
    return {
        "summary": f.summary("Words", f.int_(len(words)), "", "INR", "text"),
        "cards": [f.card("Characters", len(text), "", "INR", "int"),
                  f.card("Characters (no spaces)", len(re.sub(r"\s", "", text)), "", "INR", "int"),
                  f.card("Sentences", len(_sentences(text)), "", "INR", "int"),
                  f.card("Paragraphs", len([p for p in text.split("\n\n") if p.strip()]), "", "INR", "int")],
        "stats": [f.stat("Unique words", f.int_(len(set(w.lower() for w in words)))),
                  f.stat("Reading time", "{} min".format(max(1, round(len(words) / 200))))],
    }


def character_counter(inputs, schema):
    text = _input_text(inputs)
    no_spaces = re.sub(r"\s", "", text)
    return {
        "summary": f.summary("Characters", f.int_(len(text)), "", "INR", "text"),
        "cards": [f.card("With spaces", len(text), "", "INR", "int"),
                  f.card("Without spaces", len(no_spaces), "", "INR", "int"),
                  f.card("Letters", sum(c.isalpha() for c in text), "", "INR", "int"),
                  f.card("Digits", sum(c.isdigit() for c in text), "", "INR", "int"),
                  f.card("Bytes (UTF-8)", len(text.encode("utf-8")), "", "INR", "int")],
    }


def _case(text, mode):
    if mode == "upper":
        return text.upper()
    if mode == "lower":
        return text.lower()
    if mode == "title":
        return text.title()
    if mode == "sentence":
        return re.sub(r"(^\s*\w|[.!?]\s+\w)", lambda m: m.group(1).upper(), text.lower())
    words = _words(text)
    if mode == "camel":
        return (words[0].lower() + "".join(w.title() for w in words[1:])) if words else ""
    if mode == "pascal":
        return "".join(w.title() for w in words)
    if mode == "snake":
        return "_".join(w.lower() for w in words)
    if mode == "kebab":
        return "-".join(w.lower() for w in words)
    if mode == "constant":
        return "_".join(w.upper() for w in words)
    if mode == "dot":
        return ".".join(w.lower() for w in words)
    if mode == "path":
        return "/".join(w.lower() for w in words)
    return text


def case_converter(inputs, schema):
    mode = inputs.get("mode", "upper")
    out = _case(_input_text(inputs), mode)
    return _out("Converted ({})".format(mode), out)


def _single_case(slug, title, desc, keywords, mode):
    def fn(inputs, schema):
        return _out(title, _case(_input_text(inputs), mode))
    return fn


def slug_generator(inputs, schema):
    text = _input_text(inputs)
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return _out("Slug", slug)


def _line_tool(slug, title, desc, keywords, op, default=""):
    def fn(inputs, schema):
        lines = _lines(_input_text(inputs))
        out = op(lines)
        return _out(title, "\n".join(out))
    return fn


def _remove_dupes(lines):
    seen, out = set(), []
    for ln in lines:
        if ln not in seen:
            seen.add(ln)
            out.append(ln)
    return out


def _shuffle(lines):
    r = random.Random(0)
    out = list(lines)
    r.shuffle(out)
    return out


def _sorted_lines(lines):
    return sorted(lines, key=lambda s: s.lower())


def lorem_ipsum(inputs, schema):
    n = int(f.numval(inputs.get("paragraphs"), 3))
    base = ("Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor "
            "incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud "
            "exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.").split()
    words = (base * 40)[:40 * n]
    paras = [" ".join(words[i:i + 40]).capitalize() + "." for i in range(0, len(words), 40)]
    return _out("Lorem ipsum", "\n\n".join(paras))


def find_replace(inputs, schema):
    text = _input_text(inputs)
    find = inputs.get("find") or ""
    repl = inputs.get("replace") or ""
    if not find:
        return _out("Result", text)
    count = text.count(find)
    return _out("Result ({} replaced)".format(count), text.replace(find, repl))


def _extract(pattern, label, tag):
    def fn(inputs, schema):
        found = re.findall(pattern, _input_text(inputs))
        found = [m if isinstance(m, str) else m[0] for m in found]
        return _out("{} found: {}".format(label, len(found)), "\n".join(found))
    return fn


def text_analyzer(inputs, schema):
    text = _input_text(inputs)
    words = _words(text)
    sentences = _sentences(text)
    uniq = set(w.lower() for w in words)
    top = Counter(w.lower() for w in words).most_common(10)
    return {
        "summary": f.summary("Words", f.int_(len(words)), "", "INR", "text"),
        "cards": [f.card("Characters", len(text), "", "INR", "int"),
                  f.card("Sentences", len(sentences), "", "INR", "int"),
                  f.card("Unique words", len(uniq), "", "INR", "int"),
                  f.card("Avg word length", round(sum(len(w) for w in words) / len(words), 1) if words else 0, "", "INR", "num"),
                  f.card("Avg words/sentence", round(len(words) / len(sentences), 1) if sentences else 0, "", "INR", "num")],
        "tables": {"top": f.table(["Word", "Count"], [[w, str(c)] for w, c in top], "Most frequent words")},
    }


def reading_time(inputs, schema):
    words = len(_words(_input_text(inputs)))
    return {
        "summary": f.summary("Reading time", "{} min".format(max(1, round(words / 200))), "", "INR", "text"),
        "cards": [f.card("Words", words, "", "INR", "int"),
                  f.card("Silent reading", "{} sec".format(round(words / 200 * 60)), "", "INR", "text"),
                  f.card("Speaking", "{} sec".format(round(words / 130 * 60)), "", "INR", "text")],
    }


def strip_html(inputs, schema):
    text = re.sub(r"<[^>]+>", "", _input_text(inputs))
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return _out("Plain text", text)


def whitespace_visualizer(inputs, schema):
    text = _input_text(inputs).replace(" ", "·").replace("\t", "→\t").replace("\n", "¶\n")
    return _out("Whitespace", text)


TOOLS = [
    _schema("word-counter", "Word Counter", "Count words, characters, sentences and paragraphs as you type.", "word counter, character count", "The quick brown fox jumps over the lazy dog."),
    _schema("character-counter", "Character Counter", "Count characters with and without spaces, plus letters, digits and bytes.", "character counter, letters, bytes"),
    _schema("case-converter", "Case Converter", "Convert text between upper, lower, title, sentence, camel, snake, kebab and more.", "case converter, upper lower title",
            "Hello World Example",
            extra_inputs=[{"id": "mode", "label": "Convert to", "type": "select", "default": "upper",
                           "options": [{"value": "upper", "label": "UPPER CASE"}, {"value": "lower", "label": "lower case"},
                                       {"value": "title", "label": "Title Case"}, {"value": "sentence", "label": "Sentence case"},
                                       {"value": "camel", "label": "camelCase"}, {"value": "pascal", "label": "PascalCase"},
                                       {"value": "snake", "label": "snake_case"}, {"value": "kebab", "label": "kebab-case"},
                                       {"value": "constant", "label": "CONSTANT_CASE"}, {"value": "dot", "label": "dot.case"},
                                       {"value": "path", "label": "path/case"}]}]),
    _schema("uppercase", "Uppercase Converter", "Convert text to UPPERCASE.", "uppercase"),
    _schema("lowercase", "Lowercase Converter", "Convert text to lowercase.", "lowercase"),
    _schema("title-case", "Title Case Converter", "Capitalise the first letter of every word.", "title case"),
    _schema("sentence-case", "Sentence Case Converter", "Capitalise the first letter of each sentence.", "sentence case"),
    _schema("camel-case", "camelCase Converter", "Convert text to camelCase.", "camelCase"),
    _schema("snake-case", "snake_case Converter", "Convert text to snake_case.", "snake_case"),
    _schema("kebab-case", "kebab-case Converter", "Convert text to kebab-case.", "kebab case"),
    _schema("pascal-case", "PascalCase Converter", "Convert text to PascalCase.", "pascal case"),
    _schema("constant-case", "CONSTANT_CASE Converter", "Convert text to CONSTANT_CASE.", "constant case"),
    _schema("dot-case", "dot.case Converter", "Convert text to dot.case.", "dot case"),
    _schema("path-case", "path/case Converter", "Convert text to path/case.", "path case"),
    _schema("slug-generator", "Slug Generator", "Turn a title into a clean URL slug.", "slug generator, url slug", "My Great Blog Post!"),
    _schema("remove-duplicate-lines", "Remove Duplicate Lines", "Keep only the first of every repeated line.", "remove duplicate lines"),
    _schema("remove-empty-lines", "Remove Empty Lines", "Delete blank lines from text.", "remove empty lines"),
    _schema("remove-extra-spaces", "Remove Extra Spaces", "Collapse repeated spaces and trim whitespace.", "remove extra spaces"),
    _schema("sort-lines", "Sort Lines", "Sort lines alphabetically.", "sort lines"),
    _schema("reverse-lines", "Reverse Lines", "Flip the order of lines.", "reverse lines"),
    _schema("shuffle-lines", "Shuffle Lines", "Shuffle lines into a random order.", "shuffle lines"),
    _schema("find-replace", "Find and Replace", "Replace every occurrence of a string.", "find replace text",
            "The cat sat on the mat.",
            extra_inputs=[{"id": "find", "label": "Find", "type": "text", "default": "cat"},
                          {"id": "replace", "label": "Replace with", "type": "text", "default": "dog"}]),
    _schema("extract-emails", "Extract Emails", "Pull every email address out of text.", "extract emails"),
    _schema("extract-urls", "Extract URLs", "Find every link in text.", "extract urls"),
    _schema("extract-numbers", "Extract Numbers", "Extract all numbers from text.", "extract numbers"),
    _schema("extract-hashtags", "Extract Hashtags", "Collect #hashtags from a post.", "extract hashtags"),
    _schema("extract-mentions", "Extract Mentions", "Collect @mentions from text.", "extract mentions"),
    _schema("extract-phone-numbers", "Extract Phone Numbers", "Find phone numbers in text.", "extract phone numbers"),
    _schema("text-analyzer", "Text Analyzer", "Words, sentences, unique words and the most frequent terms.", "text analyzer, readability"),
    _schema("reading-time", "Reading Time Calculator", "Estimate reading and speaking time.", "reading time"),
    _schema("lorem-ipsum", "Lorem Ipsum Generator", "Generate placeholder paragraphs.", "lorem ipsum generator", "",
            extra_inputs=[{"id": "paragraphs", "label": "Paragraphs", "type": "number", "default": 3, "min": 1, "max": 20, "step": 1, "slider": True}]),
    _schema("strip-html-tags", "Strip HTML Tags", "Remove HTML tags and decode entities.", "strip html tags"),
    _schema("whitespace-visualizer", "Whitespace Visualizer", "Reveal spaces, tabs and line breaks.", "whitespace visualizer"),
]

TOOL_ENGINES = {
    "word-counter": word_counter,
    "character-counter": character_counter,
    "case-converter": case_converter,
    "uppercase": _single_case("uppercase", "UPPERCASE", "", "", "upper"),
    "lowercase": _single_case("lowercase", "lowercase", "", "", "lower"),
    "title-case": _single_case("title-case", "Title Case", "", "", "title"),
    "sentence-case": _single_case("sentence-case", "Sentence case", "", "", "sentence"),
    "camel-case": _single_case("camel-case", "camelCase", "", "", "camel"),
    "snake-case": _single_case("snake-case", "snake_case", "", "", "snake"),
    "kebab-case": _single_case("kebab-case", "kebab-case", "", "", "kebab"),
    "pascal-case": _single_case("pascal-case", "PascalCase", "", "", "pascal"),
    "constant-case": _single_case("constant-case", "CONSTANT_CASE", "", "", "constant"),
    "dot-case": _single_case("dot-case", "dot.case", "", "", "dot"),
    "path-case": _single_case("path-case", "path/case", "", "", "path"),
    "slug-generator": slug_generator,
    "remove-duplicate-lines": _line_tool("remove-duplicate-lines", "De-duplicated", "", "", _remove_dupes),
    "remove-empty-lines": _line_tool("remove-empty-lines", "Without blank lines", "", "", lambda ls: [l for l in ls if l.strip()]),
    "remove-extra-spaces": lambda i, s: _out("Cleaned", re.sub(r"[ \t]+", " ", _input_text(i)).strip()),
    "sort-lines": _line_tool("sort-lines", "Sorted", "", "", _sorted_lines),
    "reverse-lines": _line_tool("reverse-lines", "Reversed", "", "", lambda ls: list(reversed(ls))),
    "shuffle-lines": _line_tool("shuffle-lines", "Shuffled", "", "", _shuffle),
    "find-replace": find_replace,
    "extract-emails": _extract(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "Emails", ""),
    "extract-urls": _extract(r"https?://[^\s)]+", "URLs", ""),
    "extract-numbers": _extract(r"-?\d+(?:\.\d+)?", "Numbers", ""),
    "extract-hashtags": _extract(r"#\w+", "Hashtags", ""),
    "extract-mentions": _extract(r"@\w+", "Mentions", ""),
    "extract-phone-numbers": _extract(r"(?:\+?\d[\d\s-]{7,}\d)", "Phone numbers", ""),
    "text-analyzer": text_analyzer,
    "reading-time": reading_time,
    "lorem-ipsum": lorem_ipsum,
    "strip-html-tags": strip_html,
    "whitespace-visualizer": whitespace_visualizer,
}
