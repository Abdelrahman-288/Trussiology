# Support: reporting a problem

Thank you for trying Trussiology. When something goes wrong, a short report with the right files
is the fastest way to a fix.

## Where to report

Open an issue at **https://github.com/Abdelrahman-288/Trussiology/issues** and describe:

1. What you did, step by step (for example "Pratt truss, Run analysis, then ⋯ More → Export PDF").
2. What you expected and what happened instead. Copy any message shown on screen.
3. The version: the start-up screen shows it, and so does `VERSION.txt` in the app folder
   (`%LOCALAPPDATA%\Programs\Trussiology` after a normal install).
4. Your Windows version (Windows 10 or 11).

## Attach these files

- **The project file (`.truss`)** that shows the problem. Save it first with **Save as**. If the
  project is private, make a copy with the loads renamed or a small test truss that shows the same
  problem. A project file holds the truss, its loads, cases and settings.
- **The log file**, `%APPDATA%\Trussiology\logs\trussiology.log`. It records errors with their
  time and the place in the code. It is a text file and you can read it before you send it.

To open the log folder, use **⋯ More → Open log folder**. Paste the path into the Explorer address
bar to reach it directly:

```
%APPDATA%\Trussiology\logs
```

The log keeps about four megabytes of history (the current file and three older ones).

## Results you are not sure about

If a number looks wrong, check it first:

- The **Stiffness matrix** tab and the **Report** show every step of the method, so you can
  follow the numbers by hand.
- [docs/verification.md](verification.md) lists the tests behind each feature, and
  [docs/verification-manual.pdf](verification-manual.pdf) shows the benchmark problems with their
  expected and computed values.

If the number still looks wrong, report it with the project file, as above.

## Problems with saving or opening

- Old `.truss` and `.json` files open unchanged. If one does not open, attach it and the log.
- Autosave keeps unsaved work in `%APPDATA%\Trussiology\recovery\`. If the app closed unexpectedly,
  the next start offers to restore it. Keep that file if you can, and attach it with the report.

## Security and privacy

Trussiology makes no network calls unless you turn on **⋯ More → Check for updates**, which is off
by default. The log and the project file stay on your computer until you attach them yourself.
Remove any personal details from a file before you attach it to a public issue.
