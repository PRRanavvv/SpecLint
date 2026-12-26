# Holdout run

- Run once on 26 December 2026, on commit `f5c540e269254000c8115a9bb875032493895b33`.
- Default settings: Balanced, General, no context.
- 11 specs and their expectations written by Pranav Rana before the run, without seeing the output.
- Expectations matched to issues by hand afterwards. An expectation counts as found only when a scored issue is about the same gap in the same behaviour. A general or neighbouring issue does not count.

| Result | |
|---|---|
| Complete specs that compile with no scored issue | 6 of 6 |
| Thin specs with at least one scored issue | 5 of 5 |
| Expected gaps found | 2 of 20 |
| Contradictions found (included in the 20) | 0 of 2 |
| Clearly wrong critical issues | 1 |

Counting three loosely related failure issues as well (attendance, playlist, AutoPay) would give 5 of 20.

## UPI money transfer

> Any user with a verified bank account and a UPI PIN can send money using a UPI ID, phone number, or QR code. Transfers are capped at ₹1,00,000 per day and 20 transactions in 24 hours, while newly registered users are limited to ₹5,000 for their first 24 hours. Before money moves, the user has to enter their UPI PIN, and three wrong attempts lock UPI payments for 24 hours. If the bank server times out after debiting the money, the payment shows as "Pending" and is checked automatically for up to 3 working days. If it still fails, the amount is reversed to the sender's account within 3 working days, and if not, a "Raise Dispute" button appears on the transaction screen.

**Score 100**, compiles.

Expected: compiles, no serious issues. Met.

## IRCTC Tatkal ticket booking

> Only registered IRCTC users with a verified phone number and email can book Tatkal tickets.
> Booking opens one day before the journey date at 10:00 AM for AC classes and 11:00 AM for non-AC classes.
> One account can book at most 4 passengers per ticket and 2 Tatkal tickets per day between 10:00 AM and 12:00 PM.
> If the user's payment goes through after seats have already sold out, no ticket is issued and a full refund is sent back to the original payment method within 3 to 5 business days.
> If the user closes the page or loses internet mid-payment, the session times out after 10 minutes and the held seats go back into the available pool.

**Score 100**, compiles.

Expected: compiles, no serious issues. Met.

Worth checking, not scored:

- No one says how a booking ends

## Spotify offline downloads

> Only active Premium subscribers can download albums or playlists to listen offline. A user can store up to 10,000 songs per device across a maximum of 5 devices, and the app has to connect to the internet at least once every 30 days to keep the downloads valid. If the phone's free storage drops below 500 MB mid-download, downloading pauses automatically and shows a "Not enough storage" banner. If the Premium plan expires or the 30-day online check is missed, the downloaded tracks stay greyed out and unplayable until the user renews or reconnects.

**Score 100**, compiles.

Expected: compiles, no serious issues. Met.

## BookMyShow seat locking

> Any logged-in user can pick up to 10 seats for a single movie showtime.
> Once the user clicks "Proceed to Pay", the selected seats are locked for 8 minutes so nobody else can grab them during checkout.
> If two people tap the same seat at the exact same time, the first request to reach the server gets the lock and the other person sees "Seat no longer available".
> If the 8-minute timer runs out before payment completes, the seats are released immediately and the user is kicked back to the seat map with a "Session expired" message.
> If payment fails at the bank's end, the user can retry within whatever time is left on the 8-minute clock.

**Score 100**, compiles.

Expected: compiles, no serious issues. Met.

## College portal assignment submission

> Enrolled students in a course can upload one PDF or ZIP file up to 25 MB for an open assignment before the listed due date and time. Students can replace their uploaded file as many times as they want until the deadline, and only the latest file is kept for grading. Once the deadline passes, the upload button is disabled unless the professor enabled late submissions, in which case the file is accepted and tagged as "Late". If a student picks a file over 25 MB or an unsupported format, the portal blocks it right away and shows which rule it broke. If the connection drops halfway through uploading, the partial file is thrown away and the student sees "Upload failed, try again" so an incomplete file never gets submitted.

**Score 100**, compiles.

Expected: compiles, no serious issues. Met.

## Blinkit return order

> Customers can request a return or replacement for damaged, expired, or wrong items from their order history page within 48 hours of delivery, or within 24 hours for fresh fruits and vegetables, by uploading a photo of the item. Opened perishables, innerwear, and gift cards are not eligible for return, and each item in an order can only be returned once. Once approved, a delivery partner is assigned to pick up the item within 2 hours, and the refund goes either to Blinkit Wallet immediately or to the original payment method within 3 to 5 business days. If the customer misses the pickup, one more attempt is scheduled for the same day, after which the return request is automatically closed. If the refund fails to go through, the user sees "Refund pending" and the issue is automatically flagged for customer support.

**Score 100**, compiles.

Expected: compiles, no serious issues. Met.

Worth checking, not scored:

- No one says what happens if the return can't be requested

## Delete a WhatsApp message

> Users can delete messages they sent so nobody in the chat can see them anymore. Deleted messages can be restored from settings if you deleted them by mistake, though once a message is deleted it is gone permanently.

**Score 74**, compiles with warnings.

Expected:

- [ ] direct contradiction: says deleted messages can be restored from settings, then says they're gone permanently
- [ ] no time limit mentioned (can you delete a message from 2 years ago?)
- [ ] doesn't say what happens if the other person's phone is offline when you delete it
- [ ] doesn't say whether "delete for me" and "delete for everyone" are different

Reported:

- High: No limit on who can delete messages
- Medium: Nothing is logged or limited when messages are deleted

## Swiggy Instamart coupon codes

> Customers can type in a promo code at checkout to get a discount on their cart. The new total should update quickly.

**Score 54**, does not compile.

Expected:

- [x] "quickly" is vague
- [x] doesn't say what happens if the code is wrong, expired, or the cart is below the minimum order amount
- [ ] doesn't say if you can stack multiple coupons or just use one
- [ ] doesn't say who is eligible (like new-user-only codes or one-time use limits)

Reported:

- Critical: No one says what can be updated
- Medium: 'quickly' can't be tested
- Medium: No one says what happens if this fails

## College portal attendance view

> Students and teachers can check attendance for any semester.
> Low attendance should show a warning.
> Teachers can edit past attendance.

**Score 91**, compiles with warnings.

Expected:

- [ ] "low attendance" has no actual percentage threshold (75%? 65%?)
- [ ] doesn't restrict who can see what (can a student see another student's attendance? can any teacher edit attendance for a course they don't teach?)
- [ ] no limit on how far back teachers can edit attendance
- [ ] doesn't say what happens if attendance hasn't been uploaded yet or fails to load

Reported:

- Medium: No one says what happens if the past attendance can't be edited

Worth checking, not scored:

- No one says what input is refused

## Spotify collaborative playlist

> Anyone with the playlist link can add or remove songs. Only the playlist creator is allowed to remove songs so nobody messes it up. Changes should sync across devices.

**Score 73**, compiles with warnings.

Expected:

- [ ] direct contradiction: first sentence says anyone with the link can remove songs, second sentence says only the creator can
- [ ] doesn't say if you need a Spotify account (or Premium) to edit
- [ ] no limit on how many collaborators or songs a playlist can have
- [ ] doesn't say what happens if sync fails or two people edit the playlist at the same time while offline

Reported:

- Medium: No one says what makes a song invalid
- Medium: No one says what happens if the song can't be added
- Medium: Nothing is logged or limited when songs are removed

## UPI AutoPay for subscriptions

> Users can turn on autopay so their monthly bills get paid automatically. They can pause or cancel it whenever they want.

**Score 91**, compiles with warnings.

Expected:

- [ ] doesn't say if there's a max rupee limit or when a UPI PIN is required
- [ ] doesn't say what happens if there isn't enough balance in the bank account on the billing date (retry? cancel subscription? notify user?)
- [ ] doesn't mention whether the user gets a heads-up before money is deducted
- [ ] doesn't say what happens if the user cancels while a payment is already being processed

Reported:

- Medium: No one says what happens if the cancellation fails
