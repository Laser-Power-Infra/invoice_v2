"""Parser checks on the synthetic sample bills (real OCR path, ~30 s).  uv run --with pytest pytest  (or: python test_samples.py)"""
from pathlib import Path
from parse_invoices import parse_pages, parse_pdf, reasons, words_num

SAMPLES = Path(__file__).parent / "samples"


def test_words_num():
    assert words_num("SeventyThreeThousand FiveHundred Only") == 73500
    assert words_num("ONELACFORTYTWO THOUSAND") == 142000
    assert words_num("Eight Thousand Seven Hundred Eighty and Fifty Paise Only") == 8780.5


def test_blank_page_is_skipped():
    assert parse_pages("x.pdf", [[]]) == {"file": "x.pdf"}


def test_correct_sample():
    r = parse_pdf(SAMPLES / "sample-correct.pdf")
    assert reasons(r) == [], reasons(r)


def test_mismatch_sample():
    problems = reasons(parse_pdf(SAMPLES / "sample-mismatch.pdf"))
    assert "fo_no_match" in problems and "rate_match" in problems, problems


if __name__ == "__main__":
    for t in (test_words_num, test_blank_page_is_skipped, test_correct_sample, test_mismatch_sample):
        t()
        print("ok", t.__name__)
