# PDFSearch on the UniMelb research VM

The same program, served from `rs-l-e4ji5i.desktop.cloud.unimelb.edu.au`
(`attaylo@172.26.148.156`) at **https://ataylor.apps.cloud.unimelb.edu.au/pdfsearch/**
behind a password. Everything Linux-side lives in this folder; the program root
stays Windows-only.

## How it fits together

```
browser ──HTTPS──> apps.cloud ingress ──> VM Apache :80 ──ProxyPass /pdfsearch──> gunicorn 127.0.0.1:8095
                                          (basic auth)                            SCRIPT_NAME=/pdfsearch
                                                                                  ~/pdfsearch/app/app.py
~/PDFs            the collection, mirrored from OneDrive over ssh by the Windows task "PDFSearch sync PDFs to VM 2-hourly"
~/PDFIndex/       index.db (+ -wal/-shm), index.lock, auto-index.log — built ON the VM from ~/PDFs
```

The VM builds and updates its own index from its own copy of the PDFs: nothing
is shared with the Windows indexes, so there is no cross-machine locking to go
wrong. (From the researcher desktop the same folders happen to be visible on the
SSHFS drive `Q:`, but nothing uses that drive: robocopy onto it hung on 8 Nov.)

`config/config.json` on the VM is written once from `config.server.json`
(roots `~/PDFs`, db `~/PDFIndex/index.db` — `~` is expanded by the program, OCR on,
Tesseract from PATH, port 8095, `"server": true`) and then left alone by later
deploys; edit it on the VM. `"server": true` hides *open in app* / *show in
folder* and refuses `/open`, `/reveal` and `/open-path`, since those act on the
server's desktop; the built-in viewer does the reading.

## Files

| File | Role |
|---|---|
| `config.server.json` | Template for the VM's `config/config.json`; copied only if none exists. |
| `remote_setup.sh` | Run on the VM after every deploy (the deploy script does it): venv, requirements + gunicorn, config, systemd `--user` units `pdfsearch.service` (gunicorn, 1 worker, 4 threads), `pdfsearch-index.service` + `.timer` (half past every hour), lingering, health check. |
| `auto-index.sh` | What the timer runs: incremental update, logged to `~/PDFIndex/auto-index.log`, rotated at ~1 MB. Same lock as the web buttons. |
| `server_bootstrap.sh` | Once, with sudo: apt packages (`python3-venv`, `tesseract-ocr`, `apache2-utils`), Apache `conf-available/pdfsearch.conf` (proxy + basic auth), `/etc/apache2/pdfsearch.htpasswd`. `--password` changes the password. |
| `..\tools\sync-pdfs.ps1`, `sync-pdfs.bat` | Windows side: one `ssh` lists the VM's `~/PDFs` (name, size, mtime); the OneDrive collection (sub-folders included) is compared with it; new and changed files go up as `tar` streams through `ssh` in batches of 250, VM-only files are deleted. Built-in `tar.exe`/`ssh.exe`, no SSHFS. Logs to `index\sync-pdfs.log`. |
| `..\tools\install-sync-task.bat` | Registers the Task Scheduler job that runs the mirror every 2 hours (one machine only). |
| `..\tools\deploy.ps1`, `..\PDFSearch-DEPLOY.bat` | Windows side: scp the program, run the mirror once, run `remote_setup.sh`. |

## Keeping the PDFs in step

PDFs are only ever added to the OneDrive folder (or its sub-folders) on
Windows; the VM cannot read University OneDrive itself. So the machine that
holds the collection runs `tools\install-sync-task.bat` once, which registers
**PDFSearch sync PDFs to VM 2-hourly**: every two hours `tools\sync-pdfs.ps1`
mirrors the collection over ssh onto `~/PDFs`, and at half past every hour the
VM's timer indexes whatever arrived. A new PDF is therefore searchable on the server within about two
and a half hours of landing in OneDrive, or at once if you run
`tools\sync-pdfs.bat` and then click **Update index** on the page. Register
the task on one machine only; two mirrors of the same folder would undo
each other's deletions.

## First installation

1. On a Windows machine with the collection and an SSH key for the VM, with
   the VPN on: double-click `PDFSearch-DEPLOY.bat`. The first PDF mirror sends
   the whole collection (several GB) and prints a line per 250 files; later
   runs move only changes.
2. Once: `ssh -t attaylo@172.26.148.156 "sudo bash ~/pdfsearch/server/server_bootstrap.sh"`
   — installs the packages, asks for the user name and password the browser
   will prompt for, wires Apache. It refuses to continue if port 8095 is already
   taken; then change `"port"` in the VM's `config/config.json`, re-run
   `remote_setup.sh`, and run the bootstrap again.
3. Run `tools\install-sync-task.bat` once on that machine.
4. Open https://ataylor.apps.cloud.unimelb.edu.au/pdfsearch/ and click
   **Update with OCR** (or wait for the timer). The first full index of ~4,800
   files takes a few hours on the VM, OCR included; the page's progress popup
   and `journalctl --user -u pdfsearch -f` both show it.

## Every later change

Edit, push (`PDFSearch-PUSH.bat`), then `PDFSearch-DEPLOY.bat`. The deploy
restarts the service, so do not run it while an index job is under way unless
you are happy for the job to stop (the next update resumes).

## Runbook (on the VM)

```
systemctl --user status pdfsearch            # is it up
journalctl --user -u pdfsearch -n 50         # server and indexing output
systemctl --user list-timers pdfsearch-index # next unattended update
tail ~/PDFIndex/auto-index.log               # what the timer did
systemctl --user restart pdfsearch           # after editing config.json
curl -s http://127.0.0.1:8095/pdfsearch/help | head -3   # bypassing Apache
sudo bash ~/pdfsearch/server/server_bootstrap.sh --password   # new password
```

## Cautions

- The index holds the full page text of copyrighted papers and the server
  holds the PDFs themselves: keep the password on, and do not share the URL
  with the password.
- Never touch the other projects' Apache confs, ports or services (QGIS on
  80/443, PostgreSQL 5432, VNC 5901, Aristides 8090).
- The mirror deletes from `~/PDFs` whatever is gone from the collection, so
  never put hand-copied files there; they belong in the collection.
