# Troubleshooting store errors

## Google Play

### `Only releases with status draft may be created on draft app`

The app is still a draft, but `play_upload_bundle` defaults to
`status="completed"`. The track and the release status are separate: choosing
`track="internal"` alone doesn't fix this. To stage the bundle, keep the
intended track and pass `status="draft"`. This won't roll it out to testers.
Check the release in Play Console before starting a rollout.

### `edits.insert` → `404 Package not found`

Check the package name against the Android application ID, not the store
listing title. For a new app, `play_create_app_form` opens the form; it
doesn't create the record for you. Finish the form and upload the first
signed bundle in Play Console to associate the package with the app.
[Google's Edits API](https://developers.google.com/android-publisher/edits)
works on existing apps. If the app already has a build, check the service
account's access to that app instead of creating another record.

## App Store Connect

### `409 STATE_ERROR.ENTITY_STATE_INVALID` on `apple_submit_for_review`

Check the version with `apple_list_versions` and its submission under
**App Review**. A version already waiting for review or in review doesn't
need another submission. An open draft is different: shipstores can reuse it.
If the version is still being prepared, check that its build is `VALID`
and attached and that its required metadata is complete before submitting.
Don't cancel a submission just to clear a 409: cancelling also affects its
subscriptions.

### `409 ENTITY_ERROR.RELATIONSHIP.INVALID` on `subscriptionSubmissions`

If this is the app's first subscription, [Apple requires it to go with a new
app version](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-an-in-app-purchase/).
Check that the plan is `READY_TO_SUBMIT`. When you're ready to send it for
review, use `apple_submit_for_review` on the version with
`include_subscriptions=True` (the default). It adds the version first, then
the ready subscriptions and their group to the same draft. If a previous
submission was cancelled, see [recovering its subscription items](apple-subscriptions.md)
rather than retrying the subscription on its own.

### TestFlight: `NO_INSTALLABLE_BUILD`

An upload isn't necessarily a build a tester can install. Check
`apple_list_builds`; if the build is still processing, wait with
`apple_wait_build`. If it's `VALID`, open that build in **TestFlight** and
check its [beta build status](https://developer.apple.com/help/app-store-connect/reference/app-uploads/app-build-statuses/).
For **Missing Compliance**, answer the export compliance questions for this
build and supply any required documentation. If it's ready for testing,
check that the tester's group has access to the build.

### `altool failed`: `Defaults.properties couldn't be opened`

This is a failure in the local uploader, not an App Review rejection. Use
`apple_upload_build` with the signed `.ipa`: it uses the App Store Connect
`buildUploads` API rather than `xcrun altool`. After the upload returns
`COMPLETE`, use `apple_wait_build` to check processing; acceptance of the
upload isn't acceptance of the build.

### `401` on `/iris`

The console uses a browser session, not the API key. Check
`store_browser_session(console="apple")`. If the dedicated session expired,
call it with `relogin=True`, sign in and complete two-factor authentication
in the window, then check the session again. If there's no dedicated
profile, follow [Console features](../README.md#console-features-optional) to
set one up. Rotating the App Store Connect API key won't renew this session.
