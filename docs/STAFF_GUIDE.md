# Haunted Receipt Staff Guide

## What Patrons Receive

Each patron gets a Haunted Receipt with:

- Their haunted title and AI-edited caricature
- A large scare-level symbol
- A staff barcode at the top
- A scavenger hunt list
- A QR code for hunt progress and proof photos

The top barcode is for staff. The QR code is for patrons.

## Door Staff: Scan In And Out

Open `/staff` on a staff phone over HTTPS.

1. Tap **Start Scanner**.
2. Point the camera at the linear barcode at the top of the receipt.
3. Confirm the patron record appears.
4. Tap **Check In** when they enter.
5. When they leave, scan the same receipt and tap **Check Out**.

If camera scanning fails, type the ticket code printed under the barcode, such as `HH-1512214-ABCD`.

## Prize Desk

Youth patrons ages 14 and under are prize-eligible when they complete every scavenger hunt item.

On `/staff`, scan the receipt and check:

- Hunt count, such as `4/4`
- Prize status

If eligible and completed, give the prize and tap **Award Prize**.

The `/live` board also shows a prize-ready queue.

## Printing A Self-Registered Patron

Some patrons may register on their own phone at `/self`.

They will show a ticket code at entry. Staff should:

1. Open `/staff` or `/admin`.
2. Scan or enter the ticket code.
3. Tap **Print**.
4. Give them the printed Haunted Receipt.
5. Scan them in when they enter.

## Adjusting A Patron

In `/admin`, look up the ticket code to:

- Change scare level
- Add notes
- Print/reprint
- Mark prize awarded

Use notes for operational instructions such as:

- Needs no-scare escort
- Parent waiting outside
- Reprint given
- Manual prize approved

## What To Tell Patrons At The Kiosk

Say:

1. Enter name, age, email, zip, favorite costume, and scare level.
2. Tap **Start Camera** and allow camera permission.
3. Look at the camera and tap **Capture**.
4. Tap **Create Receipt**.
5. Wait for the receipt to print.

If camera permission fails, use **Upload** or ask staff for help.

## What To Tell Self-Registration Patrons

Say:

1. Open the self-registration link on your phone.
2. Fill out the form and take a photo.
3. Submit check-in.
4. Keep the ticket code on screen.
5. Show the code to staff at entry so they can print your receipt.

Self-registration still needs staff to print and scan the patron in.

## What To Tell Patrons About The Hunt

Say:

1. Keep your Haunted Receipt with you.
2. Find the exact objects listed on the receipt.
3. Scan the hunt QR code on the receipt.
4. Pick the matching hunt item.
5. Take a clear photo of the object.
6. If the page says try again, move closer, improve lighting, and retake the photo.
7. Complete all items for prize eligibility if you are 14 or under.

Remind patrons that the proof photo should show the object, not themselves.

## Scare Level Symbols

The receipt shows a large scare-level symbol:

- `0`: NO SCARES
- `I`: Light
- `II`: Medium
- `III`: High
- `!!!`: INSANE

Use this symbol at entry to route patrons correctly.

## Troubleshooting

If scanning fails:

- Make sure the phone is on the HTTPS URL.
- Tap **Start Scanner** again.
- Hold the receipt flat.
- Fill the scan box with the barcode.
- Increase light or reduce glare.
- Type the ticket code manually.

If a receipt will not print:

- Try **Print** again from `/staff` or `/admin`.
- Check printer paper.
- Check USB connection.
- Tell an admin to check `/api/health` and service logs.

If a hunt proof keeps failing:

- Ask the patron to photograph only the target object.
- Move closer.
- Avoid blurry/dark photos.
- Staff can manually review progress in `/staff` or `/admin`.
