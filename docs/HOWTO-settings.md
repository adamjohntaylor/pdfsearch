# How to choose the folders PDFSearch searches

1. Click *Settings*, at the top.
2. In *The collection*, press *Browse*, open the folder that holds the PDFs, and press *Use this folder*. Subfolders are taken
   in, so do not add them as well. You can also paste a path and press *Add*.
3. Press *Save*.
4. In *The index*, press *Update index*. The strip at the foot of the window shows how far it has got. A first run reads a few
   PDFs a second; you can search meanwhile, and *Stop* loses nothing.

To take a folder off the list: *remove*, *Save*, *Update index*. Its files leave the index. The PDFs stay where they are.

**A folder marked *not found*** cannot be reached now, usually because its drive is not connected. Its files stay in the index.

**Scanned PDFs** need Tesseract. The card *OCR* says whether it was found, and *Test OCR now* tries it. Then press *Update with
OCR* once. Tick *Read scanned pages at every update* if scans arrive often.

The settings are kept in `config\config.json`. There is no need to edit it. If you do, the page reads it when PDFSearch is
next started; the file before the last change is beside it as `config.json.bak`.
