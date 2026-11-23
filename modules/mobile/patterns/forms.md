# Forms and input

Text input, validation, keyboard, autofill, submit. A tag's finding level — `review-tags.md`.

---

## <a id="keyboard"></a>Keyboard and input type

- Each field sets its input type: email, phone, number, decimal, URL, password, one-time code. The keyboard matches (`mobile-form-input`).
- Return/IME action: "Next" moves to the next field, "Done"/"Go" on the last field submits when the form is valid.
- The focused field and the submit button stay visible above the keyboard (Android `windowSoftInputMode`/insets, iOS keyboard safe area, Flutter `resizeToAvoidBottomInset`). A tap outside or a scroll hides the keyboard where the platform expects it.
- Decimal input accepts the locale decimal separator (`,` in many locales); parsing uses the locale formatter (`patterns/i18n.md`).

## <a id="autofill"></a>Autofill and paste

- Login and signup fields set autofill hints / content types (`username`, `password`, `newPassword`, `oneTimeCode`, `postalAddress`, `creditCardNumber`). Password managers and SMS code autofill work.
- iOS: associated domains `webcredentials:` link the app to the site for shared passwords.
- Paste is allowed in password and code fields. Blocking paste does not add security and breaks password managers.
- Secret fields disable autocorrect, suggestions and keyboard learning (`security.md#measures`).

## <a id="validation"></a>Validation

- Check input on the client for quick feedback: on blur or on submit, not on every key press with red errors while the user types.
- The server is the authority. Server validation errors map to their fields, not only to a toast (`mobile-form-input`).
- Errors are announced to screen readers and linked to the field (`patterns/a11y.md`).
- A required field is marked; the submit button stays enabled and shows what is missing on tap. A disabled button without a reason confuses users and screen readers.

## <a id="submit"></a>Submit

- The submit control is locked while the request runs; a double tap does not send twice. The request carries an idempotency key (`architecture/data.md#timeouts`).
- Network lost during submit → the input stays, the error says what happened, retry is one tap.
- After success — a visible result and navigation by the design, the form state cleared.

## <a id="draft"></a>Drafts and leaving

- Long input or a multi-step form survives rotation and process death (`architecture/lifecycle.md#process-death`).
- Leaving a form with unsaved changes asks for confirmation once (back, swipe, tab switch).
- An edit form opened for another record loads that record and resets values and errors.
