# TraceLearn .drawio files: Google Drive link sheet (not for the report)

## How to fill this in
1. Upload each `.drawio` file to Google Drive.
2. Right-click the file and choose **Share**. Set General access to **Anyone with the link: Viewer**.
3. Choose **Copy link**. The link looks like `https://drive.google.com/file/d/FILE_ID/view?usp=sharing`.
4. Paste the link into the slot for that file, replacing `PASTE LINK HERE`.
5. Open each link in a private browser window. If it asks you to sign in, the sharing setting is wrong.

Optional: to open a file straight in draw.io, use `https://app.diagrams.net/#GFILE_ID`. Replace `FILE_ID` with the ID from the Drive link (the part between `/d/` and `/view`). For this to work for a viewer, the file must be shared as in step 2.

## The 11 files listed in Appendix C, Table C.1

| # | Figure | File | Source of the file | Google Drive link |
|---|---|---|---|---|
| 1 | 4.1 Use case diagram | usecase.drawio | **Redrawn** from the report figure, in `drawio/` | PASTE LINK HERE |
| 2 | 6.1 Deployment diagram | deployment.drawio | **New**, in `drawio/` | PASTE LINK HERE |
| 3 | 6.2 Domain model | domain.drawio | **Redrawn** from the report figure, in `drawio/` | PASTE LINK HERE |
| 4 | 6.3 Entity-relationship diagram | erd.drawio | **Redrawn** from the report figure, in `drawio/` | PASTE LINK HERE |
| 5 | 6.5 Sequence: submit and execute | seq_submit.drawio | **New**, in `drawio/` | PASTE LINK HERE |
| 6 | 6.6 Sequence: teacher review | seq_review.drawio | **New**, in `drawio/` | PASTE LINK HERE |
| 7 | 6.7 Design class diagram | class.drawio | **Redrawn** from the report figure, in `drawio/` | PASTE LINK HERE |
| 8 | 7.1 Component diagram | component.drawio | **New**, in `drawio/` | PASTE LINK HERE |
| 9 | 7.2 Activity diagram | activity.drawio | **New**, in `drawio/` | PASTE LINK HERE |
| 10 | 7.3 Sequence: analyse and diagnose | seq_diagnose.drawio | **New**, in `drawio/` | PASTE LINK HERE |
| 11 | 7.4 Learner-state machine | state.drawio | **Redrawn** from the report figure, in `drawio/` | PASTE LINK HERE |

## Extra file, only if the SSD figure is added to the report
| # | Figure | File | Source of the file | Google Drive link |
|---|---|---|---|---|
| 12 | 4.2 System sequence diagram: Submit C++ Code (proposed number) | ssd_submit.drawio | **New**, in `drawio/` | PASTE LINK HERE |

The team's original files for usecase, domain, erd, class and state were not found in the repository (any branch), in Downloads or in the connected Drive. These five were redrawn from the report figures (same elements, labels and layout), so they can be edited. If the team still has its own originals, those may replace them.

## Where the links go in the report
- The "Editable source file: X.drawio (Appendix C)" line under each figure. Select the file name and press Ctrl+K.
- Appendix C, Table C.1, "Source file" column: the same link for each row.

## Links already in the report (checked 6 Dec 2026)
| URL | Result |
|---|---|
| https://github.com/Rayaan-Raza/TraceLearn | 200, opens |
| https://trace-learn.vercel.app | 200; the frontend opens. The backend `/health` timed out on 6 Dec. |
| https://aclanthology.org/2026.eacl-short.10/ | 200, opens |
| https://doi.org/10.18653/v1/2026.eacl-short.10 | 200, opens |
| https://github.com/taisazero/mcminer | 200, opens |
| https://github.com/IBM/Project_CodeNet | 200, opens |
| https://zenodo.org/records/7449056 | Blocks scripts (403). The Zenodo API confirms the record exists: PROGpedia, DOI 10.5281/zenodo.7449056. Opens in a browser. |
| https://doi.org/10.1016/j.dib.2023.108887 | Redirects to Elsevier (PII S2352340923000057) |
| https://doi.org/10.1016/j.dib.2026.112843 | Redirects to Elsevier (PII S2352340926003951); title not confirmed |
| https://fastapi.tiangolo.com | 200, opens |
| https://react.dev | 200, opens |
| https://github.com/containers/bubblewrap | 200, opens |
| https://dbdiagram.io/d/6aca1cd250a8c6fc361b5c83 (Figure 6.4 caption) | 200, but dbdiagram answers 200 for any address. Open it while signed out to confirm the diagram is public. |
| http://localhost:5173 | Local development address; it works only on the machine running the frontend. This is not a broken link. |
