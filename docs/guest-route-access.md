# Route access inventory

Baseline: `e0b594933c4ca0d6cb9a3562bdf707114e138689`. Source inspection, not a live production probe.

Every registered application route is listed below. GET also supports HEAD/OPTIONS through Flask. Static assets are public. The obsolete standalone `views.py` is not imported by `app.py`.

## app.py

- `GET /lp` - `lp`: public; no personal write permission granted -> public; no personal write permission granted.

## routes/admin_photos.py

- `GET /admin/photos` - `index`: admin session; blueprint before_request -> admin session; blueprint before_request.
- `GET /admin/photos/list` - `photo_list`: admin session; blueprint before_request -> admin session; blueprint before_request.
- `POST /admin/photos/create_costume` - `create_costume`: admin session; blueprint before_request -> admin session; blueprint before_request.
- `POST /admin/photos/create_type` - `create_type`: admin session; blueprint before_request -> admin session; blueprint before_request.
- `GET /admin/photos/type_normalizations/<int:costume_id>` - `get_type_normalizations`: admin session; blueprint before_request -> admin session; blueprint before_request.
- `POST /admin/photos/type_normalizations/<int:costume_id>` - `save_type_normalizations`: admin session; blueprint before_request -> admin session; blueprint before_request.
- `POST /admin/photos/bulk_create` - `bulk_create`: admin session; blueprint before_request -> admin session; blueprint before_request.
- `DELETE /admin/photos/<int:photo_id>` - `delete_photo`: admin session; blueprint before_request -> admin session; blueprint before_request.

## routes/auth.py

- `GET /login` - `login`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /register` - `register`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /first-register` - `first_register`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /` - `home`: guest redirected to /login; authenticated home -> guest LP; authenticated home/setup.
- `GET /finish-login` - `finish_login`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /auth/continue` - `continue_login`: new route -> authenticated session (checked inside view); consumes validated continuation path.
- `POST /api/create-user` - `create_user`: verified Firebase bearer token -> verified Firebase bearer token.
- `POST /api/me` - `api_me`: verified Firebase bearer token -> verified Firebase bearer token.
- `POST /api/setup/username` - `setup_username`: verified Firebase bearer token -> verified Firebase bearer token.
- `POST /api/setup/icon` - `setup_icon`: verified Firebase bearer token -> verified Firebase bearer token.

## routes/billing.py

- `POST /api/create-checkout-session` - `billing_retired`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /api/resume-subscription` - `billing_retired`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /api/downgrade` - `billing_retired`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /api/check-plan` - `check_plan`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /api/save-groups` - `save_groups`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /stripe/webhook` - `stripe_webhook`: public; no personal write permission granted -> public; no personal write permission granted.

## routes/core.py

- `GET /group/<group_key>` - `group`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /<group_key>/dashboard` - `dashboard`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /terms` - `terms`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /legal` - `legal`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /switch/<group_key>` - `group_switch`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /privacy` - `privacy`: public; no personal write permission granted -> public; no personal write permission granted.

## routes/photo.py

- `GET /index/<group_key>` - `index`: authenticated session; ownership/group checks retained -> guest invitation; authenticated personal data.
- `POST /delete_user_photo/<group_key>/<int:photo_id>` - `delete_user_photo`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /delete_user_photo_image/<group_key>/<int:image_id>` - `delete_user_photo_image`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /upload_user_photo_image/<group_key>/<int:photo_id>` - `upload_user_photo_image`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /add/<group_key>` - `add`: authenticated session; ownership/group checks retained -> GET public; POST authenticated session + CSRF.
- `POST /add/<group_key>/batch` - `add_batch`: new route -> authenticated session; ownership/group checks retained.
- `GET,POST /give/<group_key>` - `give`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /get_members` - `get_members`: authenticated session; ownership/group checks retained -> public; no personal write permission granted.
- `GET /get_costumes` - `get_costumes`: authenticated session; ownership/group checks retained -> public; no personal write permission granted.
- `GET /get_types` - `get_types`: authenticated session; ownership/group checks retained -> public; no personal write permission granted.
- `GET /get_owned_members` - `get_owned_members`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /get_owned_costumes` - `get_owned_costumes`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /get_owned_types` - `get_owned_types`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /get_user_photo_detail/<group_key>/<int:photo_id>` - `get_user_photo_detail`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /update_user_photo/<group_key>/<int:photo_id>` - `update_user_photo`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.

## routes/public_catalog.py

- `GET /explore` - `index`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /explore/<group_key>` - `costume_list`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /explore/<group_key>/costumes/<int:costume_id>` - `costume_detail`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /explore/<group_key>/members/<int:member_id>/costumes` - `member_costumes`: public; no personal write permission granted -> public; no personal write permission granted.

## routes/share.py

- `GET /shared/<group_key>/<public_uuid>` - `shared_stats`: public only when owner visibility/status permits -> public only when owner visibility/status permits.
- `GET /share/<group_key>/<public_uuid>` - `shared_collection`: public only when owner visibility/status permits -> public only when owner visibility/status permits.

## routes/stats.py

- `GET /stats/<group_key>` - `stats`: authenticated session; ownership/group checks retained -> guest invitation; authenticated personal data.
- `GET /stats/member/<group_key>/<member>` - `member_detail`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /stats/member/<group_key>/id/<int:member_id>` - `member_detail_by_id`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /missing/<group_key>` - `missing`: authenticated session; ownership/group checks retained -> guest invitation; authenticated personal data.

## routes/user.py

- `GET /mypage` - `mypage`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /mypage/icon` - `icon_setting`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /mypage/icon/delete` - `delete_icon`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /change_password` - `change_password`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /edit_profile` - `edit_profile`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /confirm_delete_account` - `confirm_delete_account`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /confirm_delete_final` - `confirm_delete_final`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /toggle_share/<group_key>` - `toggle_share`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /toggle_dark_mode` - `toggle_dark_mode`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /upgrade` - `upgrade`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /payment-success` - `payment_success`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /select-group` - `select_group`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /force-select-group` - `select_group`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /logout` - `logout`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.

## want/routes.py

- `GET /want/<group_key>` - `index`: authenticated session; ownership/group checks retained -> guest invitation; authenticated personal data.
- `GET,POST /want/<group_key>/add` - `add_want`: authenticated session; ownership/group checks retained -> GET public; POST authenticated session + CSRF.
- `GET /want/get_types` - `get_types`: authenticated session; ownership/group checks retained -> public; no personal write permission granted.
- `POST /want/delete/<int:want_id>` - `delete_want`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /want/share/<public_uuid>/<group_key>` - `public_want`: public only when owner visibility/status permits -> public only when owner visibility/status permits.
- `GET /want/share_redirect/<group_key>` - `public_want_redirect`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET,POST /want/share_setting/<group_key>` - `share_setting`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /want/qr_image/<group_key>` - `want_qr_image`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /want/share_toggle/<group_key>` - `toggle_want_share`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /want/infinite/delete/<int:want_id>` - `delete_infinite`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.

## trade/routes.py

- `GET /trade/match/<public_uuid>/<group_key>` - `match_trade`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /trade/qr/<group_key>` - `qr_check`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /trade/qr/<group_key>/check` - `check_qr`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.

## trade/marketplace.py

- `GET /trade/<group_key>` - `search`: public; no personal write permission granted -> public; no personal write permission granted.
- `GET /trade/<group_key>/photos` - `photos`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /trade/<group_key>/new` - `new_listing`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /trade/listing/<public_id>/edit` - `edit_listing`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /trade/listing/<public_id>` - `listing_detail`: public; no personal write permission granted -> public; no personal write permission granted.
- `POST /trade/listing/<public_id>/visibility` - `visibility`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /trade/<group_key>/mine` - `mine`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `POST /trade/listing/<public_id>/propose` - `propose`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET /trade/<group_key>/transactions` - `transactions`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
- `GET,POST /trade/transaction/<public_id>` - `transaction`: authenticated session; ownership/group checks retained -> authenticated session; ownership/group checks retained.
