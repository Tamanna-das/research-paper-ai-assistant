"""Generate the PDF fixtures used by the test suite and the demo sample paper.

`fpdf2` is a build-time-only dependency (deliberately NOT in requirements.txt):

    pip install fpdf2
    python scripts/generate_fixtures.py

The sample paper is FICTIONAL demo content with internally consistent facts,
so you can try the app end-to-end without leaving home.
"""
from __future__ import annotations

import io
import shutil
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parents[1]

PAPER_A = (
    "Melatonin Supplementation and Sleep Onset Latency in University Students: "
    "A Randomized, Double-Blind, Placebo-Controlled Trial",
    [
        (
            "Abstract",
            "Objective: To evaluate whether nightly melatonin supplementation reduces "
            "sleep onset latency in university students with self-reported difficulty "
            "falling asleep. Methods: In a randomized, double-blind, "
            "placebo-controlled trial, 148 university students aged 18 to 30 were "
            "assigned to receive either 3 mg melatonin or placebo daily for 4 weeks. "
            "The primary endpoint was change in actigraphy-measured sleep onset "
            "latency. Results: The melatonin group showed a 22.4 percent reduction in "
            "mean sleep onset latency relative to placebo (adjusted mean difference "
            "5.4 minutes; p = 0.003). The Pittsburgh Sleep Quality Index (PSQI) "
            "improved by 3.1 points in the melatonin group. Twelve participants "
            "reported mild adverse events. Conclusions: Four weeks of 3 mg nightly "
            "melatonin reduced sleep onset latency in this young adult sample. "
            "Clinical significance with longer-term use remains to be established.",
        ),
        (
            "1. Introduction",
            "Sleep difficulty is common among university students and is associated "
            "with reduced academic performance, mood disturbance, and long-term "
            "cardiometabolic risk. Melatonin, a hormone produced by the pineal gland, "
            "is the most widely used over-the-counter sleep aid. Although numerous "
            "trials have examined melatonin in older adults and clinical populations, "
            "evidence in healthy young adults is sparse and inconsistent. The present "
            "study was designed to test the hypothesis that 3 mg of melatonin taken "
            "nightly for 4 weeks reduces sleep onset latency in university students, "
            "as measured by actigraphy rather than by self-report alone.",
        ),
        (
            "2. Methods",
            "Participants in the study (n = 148; 78 female, 70 male; mean age "
            "22.4 years, age range 18-30) were recruited from three university "
            "departments between November 2024 and February 2025. Inclusion criteria "
            "were self-reported difficulty falling asleep at least three nights per "
            "week; exclusion criteria were shift work, caffeine intake above "
            "400 mg per day, body mass index above 30, or a diagnosed sleep "
            "disorder. Participants were randomized 1:1 to melatonin 3 mg or "
            "placebo using a computer-generated sequence stratified by department. "
            "Capsules were taken at 22:00 for 28 days. The primary endpoint was "
            "change in sleep onset latency measured by actigraphy (ActiGraph "
            "9-axis) over the final week. Secondary endpoints were the Pittsburgh "
            "Sleep Quality Index (PSQI) and self-reported sleep quality. Adverse "
            "events were recorded weekly. Linear mixed models accounted for "
            "repeated measures and baseline covariates.",
        ),
        (
            "3. Results",
            "All 148 randomized participants completed the trial. The primary "
            "endpoint, mean sleep onset latency, decreased by 22.4 percent in the "
            "melatonin group relative to placebo (adjusted mean difference "
            "5.4 minutes; 95 percent confidence interval 1.9 to 8.9; p = 0.003). "
            "PSQI total scores improved by 3.1 points in the melatonin group versus "
            "0.4 points in placebo (p = 0.01). Twelve participants in the "
            "melatonin group reported mild adverse events: headache (n = 7) and "
            "dizziness (n = 5). No serious adverse events were reported.",
        ),
        (
            "4. Discussion",
            "The 22.4 percent reduction in sleep onset latency is consistent with "
            "prior meta-analyses of melatonin in clinical insomnia populations, "
            "suggesting that the effect is not limited to older or clinical samples. "
            "Several limitations should be noted. The study was conducted at a "
            "single site with a convenience sample of self-selected students, which "
            "may limit generalizability. The intervention lasted only 4 weeks, so "
            "the durability of the effect is unknown. Sleep was assessed with "
            "actigraphy rather than polysomnography, the gold standard. Finally, "
            "behavioral confounds such as screen use before bed were not "
            "systematically controlled.",
        ),
        (
            "5. Conclusion and References",
            "Four weeks of 3 mg nightly melatonin reduced sleep onset latency by "
            "22.4 percent in university students, with a mild and transient adverse "
            "event profile. A larger multicenter trial with longer follow-up is "
            "warranted before melatonin can be recommended for this population. "
            "References: [1] Akerstedt T, et al. Sleep and the academic brain. "
            "J Sleep Res. 2023;32(4):e14012. [2] Ferracioli-Oda E, et al. Effects "
            "of melatonin on sleep quality. Sleep Med Rev. 2022;62:101602. "
            "[3] Buysse DJ, et al. The Pittsburgh Sleep Quality Index. Psychiatry "
            "Res. 1989;28:193-213. [4] Hirshkowitz M, et al. National Sleep "
            "Foundation sleep duration recommendations. Sleep. 2015;38(10):"
            "1119-1130. [5] Wade A, et al. Actigraphy versus polysomnography. "
            "Sleep. 2020;43(8):zsaa144.",
        ),
    ],
)

PAPER_B = (
    "Acute Caffeine Intake and Sustained Attention in Office Workers: A Crossover Study",
    [
        (
            "Abstract",
            "Objective: To determine whether acute caffeine intake improves "
            "sustained attention in office workers. Methods: In a randomized, "
            "balanced, placebo-controlled crossover study, 40 office workers "
            "(22 female) consumed 200 mg caffeine or placebo 60 minutes before a "
            "30-minute continuous reaction time task. Results: The effect of "
            "caffeine on sustained attention was statistically significant: median "
            "reaction time was 412 ms with caffeine versus 463 ms with placebo "
            "(11 percent faster; p = 0.02). Error rates did not differ between "
            "conditions. Six participants reported mild jitteriness after caffeine. "
            "Conclusions: A single 200 mg caffeine dose improved reaction time "
            "without increasing errors in this population.",
        ),
        (
            "Methods and Results",
            "Participants were habitual caffeine consumers (2-4 cups per day) who "
            "abstained from caffeine for 12 hours before each visit. On each visit, "
            "200 mg caffeine (or matched placebo) was taken 60 minutes before a "
            "30-minute sustained attention task administered on a standardized "
            "laptop. The primary outcome was median reaction time over 300 target "
            "trials; the secondary outcome was the number of false alarms. Median "
            "reaction time was 412 ms with caffeine and 463 ms with placebo, an "
            "11 percent improvement (p = 0.02). False alarms did not differ between "
            "conditions (p = 0.71). Six participants reported mild jitteriness or a "
            "rapid heartbeat after caffeine, which resolved within two hours.",
        ),
    ],
)


def build_pdf(out: Path, title: str, pages: list[tuple[str, str]]) -> None:
    pdf = FPDF()  # A4, default margins 10 mm
    W = 190  # printable width in mm
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.multi_cell(W, 7, title)
    pdf.ln(3)
    for i, (heading, body) in enumerate(pages):
        if i > 0:
            pdf.add_page()  # one section per page => stable page numbers
        pdf.set_font("Helvetica", "B", 12)
        pdf.multi_cell(W, 6, heading)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(W, 5.5, body)
        pdf.ln(2)
    pdf.output(str(out))


def main() -> None:
    fixtures = ROOT / "backend" / "tests" / "fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)

    build_pdf(assets / "sample_paper.pdf", *PAPER_A)
    shutil.copy2(assets / "sample_paper.pdf", fixtures / "sample_paper.pdf")
    build_pdf(fixtures / "sample_paper_b.pdf", *PAPER_B)

    # A valid PDF with zero extractable text (stands in for a scanned paper).
    empty = FPDF()
    empty.add_page()
    empty.output(str(fixtures / "empty_text.pdf"))

    # A corrupted PDF: a real PDF truncated to one third of its size.
    data = (fixtures / "sample_paper.pdf").read_bytes()
    (fixtures / "corrupted.pdf").write_bytes(data[: len(data) // 3])

    # Verify the corrupted fixture really fails to parse; if pypdf is too
    # lenient, fall back to garbage bytes with a PDF header.
    from pypdf import PdfReader

    try:
        PdfReader(io.BytesIO((fixtures / "corrupted.pdf").read_bytes()), strict=False)
        print("WARNING: truncated PDF still parsed; using garbage-bytes fixture.")
        (fixtures / "corrupted.pdf").write_bytes(b"%PDF-1.4\n" + b"\x00" * 2048)
    except Exception:
        pass

    (fixtures / "notes.txt").write_text("This is a plain text file, not a PDF.\n")
    print(f"Fixtures written to: {fixtures}")
    print(f"Demo sample paper:   {assets / 'sample_paper.pdf'}")


if __name__ == "__main__":
    main()
