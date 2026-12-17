# Oncology workflow review

This is a design review from an oncology workflow perspective. It is not a
review by a practising oncologist or a clinical validation study.

| Priority | Clinical issue | What is in this release | Evidence needed next |
| --- | --- | --- | --- |
| 1 | A case label, image site and inferred target can look like a diagnosis. | The clinician summary shows case context, MRI mask status and RNA coverage separately. Model-generated masks remain labelled as drafts by origin. A source panel explains what each study measured. | Ask radiologists and oncologists to check whether they can identify source, missing input and scope in realistic cases. |
| 2 | A baseline and a follow-up may describe different lesions, dates or sequences. | Volume comparison requires ordered scan dates and an explicit same-lesion and comparable-protocol confirmation. It displays elapsed days and measured mask volume change. | Evaluate inter-reader and repeat-scan error. Report agreement by organ, sequence and contouring protocol. |
| 3 | Good cell-line ranking or a better AUROC may be mistaken for patient benefit. | Evidence stays tied to its own unit and endpoint. Group response and toxicity, conditional spread, and observed volume appear with their own labels. | A fully independent set with matched RNA, randomized regimen and endpoints is needed for the treatment interaction. An integrated model also needs same-patient imaging. |
| 4 | Treatment goals and tolerance depend on details outside the image and RNA. | A short checklist names pathology, stage, treatment intent and line, prior therapy, ECOG status, organ function and toxicity risks. The clinical section can be opened when needed. | With oncology partners, define disease-specific decision points, decision-time variables and missing-information handling. Reference the guideline version used for each decision. |
| 5 | A tool that is technically usable may still slow the clinic or cause over-reliance. | The left menu keeps steps visible and leads to the short clinician summary. Technical data stay accessible on demand. | Run a formative DECIDE-AI usability study with predefined cases, time to evidence, interpretation errors and missing-input scenarios. |

A useful first clinical workflow is to select one indication and one clinical
decision, for example pre-treatment response prediction with a fixed regimen
family. Compare a locked clinical baseline, clinical plus RNA, and clinical
plus RNA and MRI on the same external patients. For questions about treatment
benefit, design an independent treatment interaction analysis with appropriate
comparators. Measure treatment duration, grade 3 or higher toxicity and quality
of life if the intended decision uses these endpoints. They were not established
by the current tests.

[DECIDE-AI](https://doi.org/10.1038/s41591-022-01772-9) ·
[TRIPOD+AI](https://doi.org/10.1136/bmj-2023-078378) ·
[RECIST 1.1](https://doi.org/10.1016/j.ejca.2008.10.026) ·
[RANO 2.0](https://doi.org/10.1200/JCO.23.01059)
