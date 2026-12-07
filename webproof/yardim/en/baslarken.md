# Getting started

Proofshot turns a web page into an **evidence package**: a full image of the page, the SHA-256 hash of every file and
(with Pro) a trusted timestamp, all in one folder. If the package is changed later, the **Verify** section shows it.

## Three steps

1. **Create a case.** *File › New case* or the **New case** button in *Cases*. A case keeps the captures for one matter
   or client together in one folder.
2. **Type the address.** In *Capture*, enter the page address and choose the case.
3. **Press Capture.** The same screen lists what goes into the package; items with the Pro badge come with Pro.

While capturing, a separate Edge window opens, loads the page and scrolls through it (for images that load late), then
closes by itself. Do not close that window; your own browser is not touched. You can give up with **Stop** while it
runs; the unfinished folder will not verify. When it is done, the package hash and (with Pro) the timestamp results
appear on the same screen; *Verify* shows whether the folder has changed since.

With Pro a report (`rapor.pdf`) is written to the folder at the end of the capture: address, times, browser and server
details, file hashes, timestamps, steps to verify without the program and the full-page image. The report is outside the
package but carries the package hash on every page; it does not change the package. Settings › Cases turns the automatic
report off.

## What it proves and what it does not

The package shows **how the page looked from this computer at that moment** and that it has not changed since. It does
not guarantee acceptance in court and does not replace a notary's attestation; it complements it.
