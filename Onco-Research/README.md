# Onco Research

Onco Research is a local research app for studying cancer drug response. Open an
MRI, review its mask, add an RNA file, and compare the evidence for a case in
one workspace. The app can show results from clinical studies, cell lines and
computer simulations. Each result shows where it comes from.

**Research use.** The app does not rank treatments for a patient, choose a dose or
predict how much a patient's tumour will shrink.

## 1. Open the app

For Docker, see the [setup guide](DOCKER_TR.md) in Turkish. Start with the app
and SQLite. Add PostgreSQL or a local Ollama model when you need them.
For the time slider, MRI overlays and binding inputs, see the [case timeline guide](VAKA_ZAMAN_AKISI.md).

You need a current browser and Python 3.9 or later. Use the version of Python for
your system. If you have access to this private repository, choose
**Code → Download ZIP** and extract it. You can also clone it:

```sh
git clone https://github.com/ecemsorucu/onco-research.git
cd onco-research
python3 research_server.py
```

If you downloaded the ZIP, open a terminal in the extracted folder and run the
last command. On Windows the command may be `py research_server.py`. Keep the
terminal open and use the new address it prints. The address starts with
`http://127.0.0.1:` and the port can change on each run. If the browser says
**Connection refused**, start the server again and open the new address.

For a quick preview, open `START.html` directly. Use the local server for DICOM
conversion, live source searches and the local language model.

## 2. Try a case

| Step | What to do |
| --- | --- |
| 1. Case | Choose **Örnek vakayı dene** to open a demonstration case. A case with your own files needs clinical context from pathology and the treatment setting. |
| 2. MRI and mask | Open a NIfTI-1 image (`.nii` or `.nii.gz`) and an aligned mask. For DICOM follow the setup below. Review an automatic draft before accepting it. |
| 3. RNA profile | Open **RNA profili** and click **Gerçek hücre hattıyla hesapla**. A single-sample CSV or TSV needs `gene,log2_tpm1` columns. See [rna_ornek.csv](rna_ornek.csv). |
| 4. Clinician summary | Open **Hekim özeti** to see the case, MRI and RNA status. Choose **Örnek çalışmayı aç** to see numbers from a published group comparison. To measure follow-up volume, enter both scan dates, open the follow-up mask and confirm the same lesion and boundary rules. |
| 5. Transport | Open **Taşınım** to test how a chosen set of parameters changes simulated spread. Open the technical settings to see the assumptions and units. |
| 6. Protein | Open **Protein 3B** to explore experimental structures. Use the pocket button to see where a drug binds in the reference structure. |
| Research | Open **Araştırma araçları** for model tests, evidence and docking results. **Araştırma asistanı** is the source-linked question screen. |

A reviewed mask supplies the volume and shape for the transport calculation.
RNA expression can be shown next to a known target. A published result describes
the people in that study. The integrated patient model still needs a cohort with
matched imaging, RNA, treatment and outcomes.

### Use your own research files

- Use only files you are allowed to process. Keep patient identifiers out of
  filenames, questions, code and GitHub issues.
- A source checkout starts with a generated MRI example. For BraTS, obtain access
  from the [BraTS 2021 challenge](https://www.med.upenn.edu/cbica/brats2021/)
  and load permitted files through **MR ve maske**.
- The FLAIR classifier is experimental and intended for prepared brain scans.
  For other body sites you can load a compatible mask or review a region drawn
  with the tools. An enclosing box is a volume estimate for the box.
- DICOM needs `dcm2niix` on your system PATH. Choose one series in a ZIP, or a
  compatible single DICOM object. The local API converts it to NIfTI.
- A comparison of MRI masks reports observed volume change. Clinical response
  criteria depend on the disease, treatment and scan context.

## 3. Turn on the language model

The app works without a language model. To use free-text questions with the
source checkout, install Ollama and download a local model:

```sh
ollama pull qwen3
python3 research_server.py
```

Start the Ollama app or run `ollama serve` first if the service is stopped. By
default, Onco uses `qwen3` through the local Ollama API. To select a different
installed model, set `ONCO_MODEL` to its name before starting the server. For the
separate Apple Silicon app package, `Vaka_Asistanini_Ac.command` starts a bundled
runtime and downloads Qwen2.5-0.5B-Instruct on the first run. See [ASISTAN.md](ASISTAN.md).

The local model chooses relevant tools and evidence. The server checks the
selection and shows source-backed values. The local MCP server provides tools for
compound and outcome records. Approved topic, compound or disease terms can go
to public source APIs. Patient image files and RNA values are processed locally.

## 4. Find the code and results

| Folder or file | What it contains |
| --- | --- |
| [Onco_Research_Pilot.html](Onco_Research_Pilot.html), [workspace_shell.js](workspace_shell.js) | Main screen and step menu |
| [segmentation/](segmentation/) | FLAIR mask draft, manual tools and one held-out case result |
| [porous_transport.js](porous_transport.js), [permeability_fit.js](permeability_fit.js) | Spread and permeability calculations |
| [compounds/](compounds/), [docking/](docking/) | Compound data, experimental complexes and docking outputs |
| [clinical_validation/](clinical_validation/) | Patient response, randomized treatment comparison and external access plan |
| [external_test/](external_test/), [multidrug_benchmark/](multidrug_benchmark/) | Cell-line tests and multi-drug benchmark |
| [research_server.py](research_server.py), [onco_mcp.py](onco_mcp.py) | Local API and MCP tools |
| [integration/](integration/) | Small dashboard integration example |
| [docs/clinical-workflow-review.md](docs/clinical-workflow-review.md) | Oncology workflow review and validation priorities |
| [manuscript/bioengineering/](manuscript/bioengineering/) | English and Turkish Overleaf source and build steps |

## 5. Run the checks

From the project folder:

```sh
python3 -m unittest test_evidence_loop
python3 verify_release.py
```

For the data workflows, start with [reproduce.sh](reproduce.sh) and the README
in the relevant result folder. Model training and validation scripts need the
original research inputs. Download those from the cited providers under their
terms. This source repository includes code and selected research outputs.

The main limitations are the small brain segmentation experiment, the lack of
an external randomized test for individualized benefit, and the lack of a
matched patient cohort for testing imaging and RNA together. See the manuscript
for results and uncertainty.
