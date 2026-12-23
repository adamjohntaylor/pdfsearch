# How to change the words on PDFSearch's pages

The words are in two text files in the PDFSearch folder, laid out as Qualcite's are:

| File | What is in it |
|---|---|
| `app\ui\wording.txt` | headings, labels, the words on buttons and the text of the pop-ups |
| `app\ui\help.txt` | Help |

1. Open the file in Notepad.
2. Press Ctrl+F and look for the words as they are on the page.
3. Change the words under the name in square brackets. Leave the name as it is.
4. Save, and press F5 on the page. PDFSearch does not have to be started again.

If a name in square brackets shows on a page, that entry is missing from the file: put it back.

How bold, italic, tables and lists are written is at the top of each file. In Help, `{try}` after a query in a table makes the
*try* link that runs it. An entry ending in `.text-on-server` is what the shared copy on the University server shows in
place of the `.text` entry above it.

Sentences made up from numbers, such as "7 page hits in 2 documents", are not in the files.

**If your PDFSearch folder came from GitHub** (it has `PDFSearch-PUSH.bat` in it), run `PDFSearch-PUSH.bat` when you have
finished. Until you do, `PDFSearch-UPDATE.bat` stops and says that there are changes not yet sent. **If it came from a release
zip**, keep a copy of your changed file: the next release brings its own.
