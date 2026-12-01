# Aegis Privacy Policy

> **Draft, not in effect.** This policy describes Aegis as planned, before its first release. Before release, it will be checked against what the app does and given an effective date. Three details are still open: which server hosts signature updates, which DNS server the Network Shield forwards lookups to, and whether the link checker reads QR codes with the camera.

Effective date: not yet set (draft)

This policy explains how the Aegis app for Android and iOS ("the app") handles your information. The app is published by Joseph Anthony Abbott III ("I" or "me"). You can send questions about this policy to jabbottpublicsupport@gmail.com.

## In short

The app has no account, no ads, no analytics and no crash reporting, and it makes every decision about your apps, files, links and messages on your phone. What it reads and the reports it keeps stay on your phone unless you choose to export a report. It connects to the internet for only two things: to download updates to its threat signatures, and, while you have the Network Shield turned on, to forward the lookups of site names that it doesn't block (DNS lookups). I don't collect, receive, sell or share any of your information.

## What the app reads on your phone

The app reads the following to check your phone. It reads them on your phone and never uploads them, except the DNS lookups that the Network Shield forwards (see "What leaves your phone").

- Your installed apps (Android): the list of installed apps, and each app's package files, permissions and signing certificate, to scan the app and to check what access it holds.
- Your files (Android): with "All files access" turned on, scans read the files in your phone's shared storage, such as Downloads and Documents, and check them against the threat signatures and rules. Android doesn't let any app read other apps' private storage, so scans can't. Without "All files access", scans cover your installed apps only, and each report says what was skipped. On iOS, the app doesn't read your files or scan your apps.
- Your phone's security settings: the Device audit reads settings that affect your phone's security, such as whether a screen lock is set and how recent your security update is, and, on Android, which apps hold powerful access, such as notification access. It never changes a setting.
- Links you check: a link you paste into the link checker, or the text of a QR code you check with it.
- Notifications (Android, only if you turn on Scam alerts): the title and text of message notifications as they arrive, to spot scams.
- Text messages from unknown senders (iOS, only if you turn on SMS filtering in iOS Settings): iOS gives the app the sender and text of each SMS or MMS from someone who isn't in your contacts, and the app decides on your phone whether it goes to the Junk list. The app keeps no record of these messages.
- The names of sites your apps look up (only while the Network Shield is on): see "What leaves your phone".

## What the app stores on your phone

- Reports: one for each scan and device check, with when it ran, what it covered, what it skipped and why, and each finding. A finding names the file's path or the app, the rule that matched and what you chose to do about it. A finding from a scam alert records the app the message came in, the time and the link or phrase that matched, never the whole message. Reports never contain the contents of your files. They stay until you delete them.
- The Network Shield's log (only while the Shield is on): the names it blocked and when, and, on Android, which app looked each one up.
- Keep lists: the files, apps and sites you chose to keep or allow after a warning.
- Signature updates: the threat data the app downloads. It contains nothing about you.
- Settings: your theme, your toggles, the scan schedule, when you first opened the app, and whether it has asked you to rate it (so it asks only once).

The app keeps all of this in its private storage, in a database that it doesn't encrypt itself; your phone's own storage encryption protects it (see "Security"). The app keeps its data out of Android's cloud backup and device-to-device transfer, and out of iCloud and computer backups, so none of it is copied to Google's or Apple's servers or to another phone unless you export it yourself.

## What leaves your phone

- Signature updates: before each scheduled scan or nightly check, and when you ask, the app downloads the newest signature update with an ordinary HTTPS request. The request carries no account, device identifier, list of apps or anything about your files. Like every internet request, it shows the server that hosts the updates your IP address and the time, and that server may keep them in its logs under its own privacy policy. The app checks each update's digital signature before it uses it.
- The Network Shield (off until you turn it on): before an app on your phone connects to a site, it looks up the site's name, such as example.com, to find its address. This is a DNS lookup. While the Shield is on, your phone sends these lookups to the app. The app checks each name on your phone, answers a blocked name itself so the site doesn't load, and forwards the other lookups to a DNS server. That server sees each forwarded name and your IP address, as your network's DNS server does when the Shield is off. The Shield sees only these names: it never sees what your apps send or receive, never installs a certificate and never decrypts your traffic. If it fails, your phone goes back to its usual DNS server, and the app tells you.

Nothing else leaves your phone. The app never sends your files, their fingerprints (hashes), your list of apps or your reports anywhere, and it sends the names of sites only in the DNS lookups that the Shield forwards.

## What the app doesn't collect

The app doesn't collect or send your name, email address, phone number, contacts, location, device identifiers, advertising ID or usage statistics. It contains no advertising, analytics or crash-reporting code.

## Permissions

On Android:

- All files access (MANAGE_EXTERNAL_STORAGE): lets scans read every file in your phone's shared storage. Before your first scan, the app explains why and opens Android's settings, where you can turn it on.
- See all apps (QUERY_ALL_PACKAGES): lets the app list every installed app, to scan it and check its access.
- Internet (INTERNET): downloads signature updates and, while the Network Shield is on, forwards DNS lookups.
- Foreground service: keeps a scan running after you leave the app, with a notification that shows its progress.
- Notifications (POST_NOTIFICATIONS): shows scan progress and what scans find.
- Uninstall apps (REQUEST_DELETE_PACKAGES): opens Android's own uninstall prompt for an app you chose to remove. Android asks you to confirm each one.
- VPN (only if you turn on the Network Shield): Android asks you to allow a VPN connection, which the Shield uses to receive DNS lookups and nothing else.
- Notification access (only if you turn on Scam alerts): you grant it in Android's settings, and it lets the app read notifications as they arrive.

On iOS:

- VPN configuration (only if you turn on the Network Shield): iOS asks you to add a VPN configuration, which the Shield uses to receive DNS lookups and nothing else.
- SMS filtering (only if you choose the app as your SMS filter in iOS Settings): lets the app sort messages from unknown senders.
- Camera (only when you check a QR code with the camera): reads the QR code. The picture stays on your phone and isn't saved.
- Background tasks: let the nightly device check run. You can turn them off with Background App Refresh in iOS Settings.

The app never asks for an accessibility service, device administration, a certificate, permission to read your text messages on Android, your location, your contacts, the microphone or your advertising ID.

## Reports you export

A report, or a month of reports, saved or shared as a CSV or PDF file contains what the report shows, including file paths, app names and findings, and is not encrypted. It goes only where you choose: a folder on your phone, a cloud drive, or an app you pick to share it with, and that destination's own privacy policy then applies. Copies made for sharing are deleted from the app's storage the next time the app starts.

## Rating and sharing

These options open the store or your phone's share sheet. Aegis itself sends nothing.

- Rating prompt: once, at least 7 days after you first open the app, the app asks Google Play or the App Store to offer you a chance to rate it. The store decides whether to show anything, and its own privacy policy applies to any rating or review you leave.
- Rate: opens the app's page in Google Play or the App Store, where that store's privacy policy applies to any rating or review you leave.
- Share: opens your phone's share sheet with a short message and a link to the app's store page. You choose whether to send it and to whom.

## Google Play

If you get the app from Google Play, Google handles your purchase and download under its own privacy policy (https://policies.google.com/privacy). Google gives me information about sales, such as order numbers, prices and the country of purchase, and statistics such as install counts. If you have agreed to share usage and diagnostics data with Google, Google may also give me crash and performance reports for the app, which describe the error, the app version and the device model, not your files or reports. I use this information only to fulfill orders, meet tax and legal obligations, and fix problems in the app.

## The App Store

If you get the app from the App Store, Apple handles your purchase and download under its own privacy policy (https://www.apple.com/legal/privacy/). Apple gives me information about sales, such as units sold, prices and the country or region of purchase, and statistics such as download counts. If you have agreed to share analytics with app developers, Apple may also give me crash reports and usage statistics for the app, which describe the error, the app version and the device model, not your files or reports. I use this information only to fulfill orders, meet tax and legal obligations, and fix problems in the app.

## If you contact me

If you email me, I receive your email address and whatever you choose to include. I use them only to answer you, and I delete the conversation when it is no longer needed. Please don't send me a file or app you think is harmful; describe it instead.

## Deleting your data

Your data is only on your phone, and in any reports you exported. To delete reports, delete them on the app's Reports screen. To delete everything, uninstall the app, which removes its reports, settings and signature updates from your phone. Delete exported reports wherever you saved them. Because I don't hold any of your data, there is nothing for me to delete.

## Your rights

Depending on where you live, laws such as the EU General Data Protection Regulation or the California Consumer Privacy Act give you rights to access, correct, delete or move your personal information. Because the app keeps your information only on your phone, you can use these rights directly in the app: view your reports, export them, and delete them. For anything else, email me.

## Children

The app is not directed to children under 13. It collects no personal information from anyone, children included.

## Security

The app keeps your reports and settings in its private storage, which other apps can't read. Your phone's storage encryption protects them while the phone is off, and after a restart until you first unlock it; the app doesn't add encryption of its own. The app checks the digital signature of every signature update before it uses it, so it refuses a changed or forged update. No protection is perfect: someone who can unlock your phone can open the app and read your reports, and on a compromised (rooted or jailbroken) phone, other apps may be able to read them.

## Changes to this policy

If this policy changes, the new version will be posted at the same address and included in the next app update, with a new effective date. Significant changes will also be described in the app's release notes.

## Contact

Joseph Anthony Abbott III, jabbottpublicsupport@gmail.com
