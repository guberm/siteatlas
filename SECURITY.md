# Security and responsible use

SiteAtlas is a local capture and evidence tool. It does not operate a hosted
service, does not send telemetry, and does not bypass access controls.

## What SiteAtlas will not do

- It will not log in for you.
- It will not solve a CAPTCHA.
- It will not bypass a paywall, bot challenge, or access-control system.
- It will not submit a form or call a non-GET endpoint during `--interact`.
- It will not copy a session token into reports.
- It will not claim that server-side behavior was reproduced.

## Authorised sessions

`--auth-state` accepts a Playwright storage state that you create yourself. The
state can contain cookies and local storage tokens. Store it outside the output
directory, restrict file permissions, and delete it when the capture is done.

Never commit a storage state file, a token, or a private page capture to a public
repository. Treat an atlas of a private application as private data.

## Interaction safety

`--interact` is conservative but still changes visible page state:

- it skips links, buttons, form fields, and forms;
- it blocks non-GET requests;
- it limits the number of clicks;
- it takes a screenshot after each click.

Run it only on a test account or a page where clicking a safe div is acceptable.

## Copyright and permission

Only capture sites and content you have the right to inspect and reuse. A capture
is not a license to copy a brand, copy, image, font, or private application.
Respect local law, contracts, terms of service, and robots.txt.

## Reporting a vulnerability

Open a private security report through GitHub if the repository has private
vulnerability reporting enabled. Do not attach real cookies, tokens, private URLs,
or production data to a public issue.
