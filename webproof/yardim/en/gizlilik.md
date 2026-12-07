# Privacy

**What stays on your computer:** case folders and the captures in them (where you choose), settings and the log file
(`%LOCALAPPDATA%\Proofshot`). Captured addresses and file paths are not written to the log. Session cookies and
authorisation headers are kept out of the page archive (WARC, Pro) for privacy: when you hand over a package captured
while signed in to a site, your session does not go with it.

**The program's only network traffic is:**

- The page you ask to capture (the browser opens it).
- Timestamp (Pro): only a hash of the package goes to the timestamp authority; no page, address or file.
- License (Pro): the key and an irreversible fingerprint of the computer.

**The browser's own traffic:** the page is opened with Microsoft Edge (or Google Chrome if Edge is missing) on your
computer, in a separate profile. The browser's own services also use the network; among them is the security service
that checks visited addresses (SmartScreen in Edge), which may send those addresses to the browser's maker. The program
cannot turn all of these off; the setting that would do so also affects your own browser.

There is no usage tracking, no advertising and no crash report sending. Captured pages may contain other people's
personal data; you are responsible for that data, and it stays only on your computer.
